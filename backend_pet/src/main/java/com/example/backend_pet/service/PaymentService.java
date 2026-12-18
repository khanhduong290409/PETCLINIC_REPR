package com.example.backend_pet.service;

import com.example.backend_pet.dto.PaymentLinkResponse;
import com.example.backend_pet.entity.Invoice;
import com.example.backend_pet.entity.Order;
import com.example.backend_pet.repository.OrderRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class PaymentService {

    @Value("${sepay.api-key}")
    private String apiKey;

    @Value("${sepay.account-number}")
    private String accountNumber;

    @Value("${sepay.account-name}")
    private String accountName;

    @Value("${sepay.bank-code}")
    private String bankCode;

    private final OrderRepository orderRepository;
    private final InvoiceService invoiceService;

    // ──────────────────────────────────────────────────────────────
    // Tạo QR VietQR cho đơn hàng
    // Không cần gọi API SePay — dùng VietQR public API để tạo ảnh QR
    // User quét QR → chuyển khoản với nội dung = orderNumber
    // SePay detect giao dịch → gọi webhook về server
    // ──────────────────────────────────────────────────────────────
    // userId lấy từ JWT ở controller — chỉ chủ đơn hàng mới tạo được mã QR
    public PaymentLinkResponse createPaymentLink(Long orderId, Long userId) {
        Order order = findOwnedOrder(orderId, userId);
        return buildPaymentLink(order.getId(), order.getOrderNumber(), order.getTotalAmount().intValue());
    }

    // QR thanh toán hóa đơn khám — cùng tài khoản, nội dung "SEVQR HD{id}"
    public PaymentLinkResponse createInvoicePaymentLink(Long invoiceId, Long userId) {
        Invoice invoice = invoiceService.findOwnedInvoice(invoiceId, userId);
        if (invoice.getPaymentStatus() == Invoice.PaymentStatus.PAID) {
            throw new RuntimeException("Hóa đơn này đã thanh toán");
        }
        return buildPaymentLink(invoice.getId(), invoice.getInvoiceNumber(), invoice.getTotalAmount().intValue());
    }

    public String checkInvoicePaymentStatus(Long invoiceId, Long userId) {
        Invoice invoice = invoiceService.findOwnedInvoice(invoiceId, userId);
        return invoice.getPaymentStatus().name();
    }

    // Dùng chung cho đơn hàng (ORD{id}) và hóa đơn khám (HD{id})
    private PaymentLinkResponse buildPaymentLink(Long id, String code, int amount) {
        // Vietinbank yêu cầu nội dung phải bắt đầu bằng SEVQR thì SePay mới detect được
        String content = "SEVQR " + code;

        // Tạo URL ảnh QR từ VietQR (free, không cần đăng ký)
        // Format: https://img.vietqr.io/image/{bankCode}-{accountNumber}-{template}.png
        String encodedContent = URLEncoder.encode(content, StandardCharsets.UTF_8);
        String encodedName = URLEncoder.encode(accountName, StandardCharsets.UTF_8);
        String qrUrl = String.format(
                "https://img.vietqr.io/image/%s-%s-compact2.png?amount=%d&addInfo=%s&accountName=%s",
                bankCode, accountNumber, amount, encodedContent, encodedName
        );
        //    // VD: https://img.vietqr.io/image/ICB-1234567890-compact2.png?amount=150000&addInfo=SEVQR+ORD-xxx

        return PaymentLinkResponse.builder()
                .orderCode(id)
                .qrCode(qrUrl)
                .checkoutUrl(qrUrl)
                .paymentLinkId(code)
                .paymentStatus("PENDING")
                .orderNumber(code)
                .transferContent(content)
                .accountNumber(accountNumber)
                .bankName(bankCode)
                .amount(amount)
                .build();
    }

    // ──────────────────────────────────────────────────────────────
    // Verify request webhook đến từ SePay thật
    // SePay gửi header: Authorization: Apikey YOUR_API_KEY
    // ──────────────────────────────────────────────────────────────
    public boolean verifyWebhookApiKey(String authorizationHeader) {
        if (authorizationHeader == null) return false;
        String expected = "Apikey " + apiKey;
        return expected.equals(authorizationHeader);
    }

    // ──────────────────────────────────────────────────────────────
    // Match giao dịch SePay với đơn hàng
    // SePay gửi field "content" = nội dung chuyển khoản
    // Ta tìm đơn hàng có orderNumber nằm trong content đó
    // ──────────────────────────────────────────────────────────────
    public void processWebhookTransaction(Map<String, Object> data) {
        String content = (String) data.get("content");
        String transferType = (String) data.get("transferType");
        Object amountObj = data.get("transferAmount");

        // Chỉ xử lý giao dịch tiền VÀO
        if (!"in".equals(transferType)) return;
        if (content == null || amountObj == null) return;

        int transferAmount = Integer.parseInt(amountObj.toString());

        // Hóa đơn khám: content "SEVQR HD12" → "HD12"
        String invoiceNumber = findCodeWithPrefix(content, "HD");
        if (invoiceNumber != null) {
            invoiceService.markPaidByTransfer(invoiceNumber, transferAmount);
            return;
        }

        // Đơn hàng: content "SEVQR ORD123" → "ORD123"
        String orderNumber = findCodeWithPrefix(content, "ORD");
        if (orderNumber == null) return;

        // Query thẳng vào DB thay vì load toàn bộ rồi filter
        orderRepository.findByOrderNumberAndPaymentStatus(orderNumber, Order.PaymentStatus.PENDING)
                .ifPresent(order -> {
                    if (order.getTotalAmount().intValue() == transferAmount) {
                        order.setPaymentStatus(Order.PaymentStatus.PAID);
                        orderRepository.save(order);
                    }
                });
    }

    // ──────────────────────────────────────────────────────────────
    // Kiểm tra trạng thái thanh toán của đơn hàng (dùng cho polling)
    // SePay không có API check status → đọc thẳng từ DB
    // ──────────────────────────────────────────────────────────────
    public String checkPaymentStatus(long orderId, Long userId) {
        Order order = findOwnedOrder(orderId, userId);
        return order.getPaymentStatus().name();
    }

    // Tìm từ bắt đầu bằng prefix (HD / ORD) và theo sau là số trong nội dung chuyển khoản
    private String findCodeWithPrefix(String content, String prefix) {
        for (String part : content.split("\\s+")) {
            String upper = part.toUpperCase();
            if (upper.startsWith(prefix) && upper.length() > prefix.length()
                    && upper.substring(prefix.length()).chars().allMatch(Character::isDigit)) {
                return upper;
            }
        }
        return null;
    }

    // Lấy đơn hàng và kiểm tra đơn thuộc user đang đăng nhập
    private Order findOwnedOrder(Long orderId, Long userId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new RuntimeException("Order not found: " + orderId));
        if (!order.getUser().getId().equals(userId)) {
            throw new RuntimeException("Unauthorized");
        }
        return order;
    }
}
