package com.example.backend_pet.service;

import com.example.backend_pet.dto.InvoiceResponse;
import com.example.backend_pet.entity.Appointment;
import com.example.backend_pet.entity.Invoice;
import com.example.backend_pet.entity.InvoiceItem;
import com.example.backend_pet.entity.MedicalRecord;
import com.example.backend_pet.entity.PetService;
import com.example.backend_pet.entity.PrescriptionItem;
import com.example.backend_pet.entity.Product;
import com.example.backend_pet.repository.InvoiceRepository;
import com.example.backend_pet.repository.MedicalRecordRepository;
import com.example.backend_pet.repository.ProductRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.util.HtmlUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

// Hóa đơn khám: lập khi lịch hoàn thành, trừ kho thuốc đã phát, thu tiền mặt tại quầy hoặc chuyển khoản QR
@Service
@RequiredArgsConstructor
public class InvoiceService {

    private final InvoiceRepository invoiceRepository;
    private final MedicalRecordRepository medicalRecordRepository;
    private final ProductRepository productRepository;
    private final EmailService emailService;

    private static final DateTimeFormatter DATE_TIME_FORMAT = DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm");

    // Gọi trong transaction hoàn thành lịch (bác sĩ hoặc admin). Hết thuốc thì ném lỗi → cả việc hoàn thành bị rollback.
    public void createInvoiceForBooking(List<Appointment> group) {
        Appointment first = group.get(0);
        if (invoiceRepository.existsByBookingCode(first.getBookingCode())) {
            return; // đã lập rồi — không lập lại, không trừ kho lần nữa
        }

        List<InvoiceItem> items = new ArrayList<>();
        Map<Long, Integer> medicineQuantities = new HashMap<>(); // productId → tổng số lượng của cả lượt đặt

        for (Appointment appointment : group) {
            String petName = appointment.getPet().getName();

            for (PetService service : appointment.getServices()) {
                items.add(InvoiceItem.builder()
                        .petName(petName)
                        .itemType(InvoiceItem.ItemType.SERVICE)
                        .name(service.getTitle())
                        .quantity(1)
                        .unitPrice(service.getPrice())
                        .build());
            }

            MedicalRecord record = medicalRecordRepository.findByAppointmentId(appointment.getId()).orElse(null);
            if (record == null) {
                continue;
            }
            for (PrescriptionItem prescriptionItem : record.getPrescriptionItems()) {
                // Thuốc ngoài danh mục (không có productId) chỉ ghi vào bệnh án, không tính tiền
                if (prescriptionItem.getProductId() == null || prescriptionItem.getQuantity() == null) {
                    continue;
                }
                Product product = productRepository.findById(prescriptionItem.getProductId()).orElse(null);
                if (product == null) {
                    continue; // thuốc đã bị xóa khỏi danh mục
                }
                items.add(InvoiceItem.builder()
                        .petName(petName)
                        .itemType(InvoiceItem.ItemType.MEDICINE)
                        .name(prescriptionItem.getMedicineName())
                        .quantity(prescriptionItem.getQuantity())
                        .unitPrice(product.getPrice())
                        .build());
                medicineQuantities.merge(product.getId(), prescriptionItem.getQuantity(), Integer::sum);
            }
        }

        checkMedicineStock(medicineQuantities);
        deductMedicineStock(medicineQuantities);

        BigDecimal total = BigDecimal.ZERO;
        for (InvoiceItem item : items) {
            total = total.add(item.getUnitPrice().multiply(BigDecimal.valueOf(item.getQuantity())));
        }

        Invoice invoice = Invoice.builder()
                .invoiceNumber("TEMP")
                .user(first.getUser())
                .bookingCode(first.getBookingCode())
                .items(items)
                .totalAmount(total)
                .build();
        Invoice saved = invoiceRepository.save(invoice);
        // Có id rồi mới đặt số hóa đơn (cùng cách đặt ORD{id} của đơn hàng)
        saved.setInvoiceNumber("HD" + saved.getId());
        invoiceRepository.save(saved);
    }

    // Tổng số lượng từng thuốc phải ≤ tồn kho. Dùng khi bác sĩ lưu đơn thuốc và khi hoàn thành lịch.
    public void checkMedicineStock(Map<Long, Integer> quantityByProductId) {
        for (Map.Entry<Long, Integer> entry : quantityByProductId.entrySet()) {
            Product product = productRepository.findById(entry.getKey())
                    .orElseThrow(() -> new RuntimeException("Thuốc không còn trong danh mục, vui lòng chọn lại"));
            int needed = entry.getValue();
            if (product.getStock() < needed) {
                throw new RuntimeException("Thuốc \"" + product.getName() + "\" chỉ còn "
                        + product.getStock() + " trong kho (đang kê " + needed + ")");
            }
        }
    }

    private void deductMedicineStock(Map<Long, Integer> quantityByProductId) {
        for (Map.Entry<Long, Integer> entry : quantityByProductId.entrySet()) {
            Product product = productRepository.findById(entry.getKey()).orElseThrow();
            product.setStock(product.getStock() - entry.getValue());
            productRepository.save(product);
        }
    }

    // Khách xem hóa đơn của lượt khám của mình
    public InvoiceResponse getInvoiceForCustomer(String bookingCode, Long userId) {
        // Lịch hoàn thành trước khi có chức năng hóa đơn thì không có hóa đơn
        Invoice invoice = invoiceRepository.findByBookingCode(bookingCode)
                .orElseThrow(() -> new RuntimeException("Lịch khám này chưa có hóa đơn"));
        if (!invoice.getUser().getId().equals(userId)) {
            throw new RuntimeException("Unauthorized");
        }
        return mapToResponse(invoice);
    }

    // Dùng cho thanh toán QR — hóa đơn phải thuộc người đang đăng nhập
    public Invoice findOwnedInvoice(Long invoiceId, Long userId) {
        Invoice invoice = invoiceRepository.findById(invoiceId)
                .orElseThrow(() -> new RuntimeException("Invoice not found"));
        if (!invoice.getUser().getId().equals(userId)) {
            throw new RuntimeException("Unauthorized");
        }
        return invoice;
    }

    public List<InvoiceResponse> getAllInvoices() {
        List<InvoiceResponse> result = new ArrayList<>();
        for (Invoice invoice : invoiceRepository.findAllByOrderByCreatedAtDesc()) {
            result.add(mapToResponse(invoice));
        }
        return result;
    }

    // Admin bấm "Đã thu tiền" khi khách trả tiền mặt tại quầy
    @Transactional
    public InvoiceResponse markPaidByCash(Long invoiceId) {
        Invoice invoice = invoiceRepository.findById(invoiceId)
                .orElseThrow(() -> new RuntimeException("Invoice not found"));
        if (invoice.getPaymentStatus() == Invoice.PaymentStatus.PAID) {
            throw new RuntimeException("Hóa đơn này đã thanh toán");
        }
        markPaid(invoice, Invoice.PaymentMethod.CASH);
        return mapToResponse(invoiceRepository.save(invoice));
    }

    // Webhook SePay: chuyển khoản đúng số hóa đơn + đúng số tiền thì đánh dấu đã thanh toán
    @Transactional
    public void markPaidByTransfer(String invoiceNumber, int transferAmount) {
        invoiceRepository.findByInvoiceNumberAndPaymentStatus(invoiceNumber, Invoice.PaymentStatus.PENDING)
                .ifPresent(invoice -> {
                    if (invoice.getTotalAmount().intValue() == transferAmount) {
                        markPaid(invoice, Invoice.PaymentMethod.QR);
                        invoiceRepository.save(invoice);
                    }
                });
    }

    private void markPaid(Invoice invoice, Invoice.PaymentMethod method) {
        invoice.setPaymentStatus(Invoice.PaymentStatus.PAID);
        invoice.setPaymentMethod(method);
        invoice.setPaidAt(LocalDateTime.now());
        sendReceiptEmailAfterCommit(invoice);
    }

    // Gửi hóa đơn qua email để khách lưu, xem lại — chỉ gửi khi đã thanh toán.
    // Dựng nội dung ngay (còn trong transaction), chỉ gửi sau khi commit: rollback thì không gửi.
    // Lỗi gửi mail chỉ ghi log (EmailService không ném exception), không ảnh hưởng việc thanh toán.
    private void sendReceiptEmailAfterCommit(Invoice invoice) {
        String toEmail = invoice.getUser().getEmail();
        String toName = invoice.getUser().getFullName();
        String subject = "[PawCare] Hóa đơn " + invoice.getInvoiceNumber();
        String html = buildReceiptHtml(invoice);

        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                emailService.sendEmail(toEmail, toName, subject, html);
            }
        });
    }

    private String buildReceiptHtml(Invoice invoice) {
        String paymentMethodLabel = "Tiền mặt";
        if (invoice.getPaymentMethod() == Invoice.PaymentMethod.QR) {
            paymentMethodLabel = "Chuyển khoản QR";
        }

        StringBuilder html = new StringBuilder();
        html.append("<div style=\"font-family: Arial, sans-serif; font-size: 15px; color: #333;\">");
        html.append("<p>Xin chào <b>").append(escape(invoice.getUser().getFullName())).append("</b>,</p>");
        html.append("<p>Cảm ơn bạn đã sử dụng dịch vụ của PawCare. Dưới đây là hóa đơn lượt khám của bạn.</p>");

        html.append("<p>");
        html.append("Số hóa đơn: <b>").append(escape(invoice.getInvoiceNumber())).append("</b><br>");
        html.append("Mã lịch khám: <b>").append(escape(invoice.getBookingCode())).append("</b><br>");
        html.append("Thanh toán: <b>").append(paymentMethodLabel).append("</b> lúc ")
                .append(invoice.getPaidAt().format(DATE_TIME_FORMAT));
        html.append("</p>");

        html.append("<table cellpadding=\"6\" style=\"border-collapse: collapse; width: 100%; max-width: 560px;\">");
        html.append("<tr style=\"background: #f3f4f6; text-align: left;\">");
        html.append("<th>Thú cưng</th><th>Dịch vụ / Thuốc</th><th style=\"text-align: right;\">SL</th>");
        html.append("<th style=\"text-align: right;\">Thành tiền</th></tr>");
        for (InvoiceItem item : invoice.getItems()) {
            BigDecimal amount = item.getUnitPrice().multiply(BigDecimal.valueOf(item.getQuantity()));
            html.append("<tr style=\"border-top: 1px solid #e5e7eb;\">");
            html.append("<td>").append(escape(item.getPetName())).append("</td>");
            html.append("<td>").append(escape(item.getName())).append("</td>");
            html.append("<td style=\"text-align: right;\">").append(item.getQuantity()).append("</td>");
            html.append("<td style=\"text-align: right;\">").append(formatMoney(amount)).append("</td>");
            html.append("</tr>");
        }
        html.append("<tr style=\"border-top: 2px solid #d1d5db;\">");
        html.append("<td colspan=\"3\"><b>Tổng cộng</b></td>");
        html.append("<td style=\"text-align: right;\"><b>").append(formatMoney(invoice.getTotalAmount())).append("</b></td>");
        html.append("</tr>");
        html.append("</table>");

        html.append("<p>Bạn cũng có thể xem lại hóa đơn trong mục \"Lịch khám của tôi\" trên website PawCare.</p>");
        html.append("<p>Trân trọng,<br>Phòng khám thú y PawCare</p>");
        html.append("</div>");
        return html.toString();
    }

    // 150000 → "150.000đ"
    private String formatMoney(BigDecimal value) {
        return String.format("%,d", value.longValue()).replace(',', '.') + "đ";
    }

    // Tên pet, tên thuốc do người dùng nhập — escape để không chèn được HTML vào email
    private String escape(String text) {
        if (text == null) {
            return "";
        }
        return HtmlUtils.htmlEscape(text, "UTF-8");
    }

    private InvoiceResponse mapToResponse(Invoice invoice) {
        List<InvoiceResponse.Item> items = new ArrayList<>();
        for (InvoiceItem item : invoice.getItems()) {
            items.add(InvoiceResponse.Item.builder()
                    .petName(item.getPetName())
                    .itemType(item.getItemType().name())
                    .name(item.getName())
                    .quantity(item.getQuantity())
                    .unitPrice(item.getUnitPrice())
                    .amount(item.getUnitPrice().multiply(BigDecimal.valueOf(item.getQuantity())))
                    .build());
        }

        String paymentMethod = null;
        if (invoice.getPaymentMethod() != null) {
            paymentMethod = invoice.getPaymentMethod().name();
        }

        return InvoiceResponse.builder()
                .id(invoice.getId())
                .invoiceNumber(invoice.getInvoiceNumber())
                .bookingCode(invoice.getBookingCode())
                .customerName(invoice.getUser().getFullName())
                .customerPhone(invoice.getUser().getPhone())
                .items(items)
                .totalAmount(invoice.getTotalAmount())
                .paymentStatus(invoice.getPaymentStatus().name())
                .paymentMethod(paymentMethod)
                .createdAt(invoice.getCreatedAt())
                .paidAt(invoice.getPaidAt())
                .build();
    }
}
