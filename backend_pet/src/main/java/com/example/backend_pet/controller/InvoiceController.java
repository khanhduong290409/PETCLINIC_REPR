package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.InvoiceResponse;
import com.example.backend_pet.dto.PaymentLinkResponse;
import com.example.backend_pet.service.InvoiceService;
import com.example.backend_pet.service.PaymentService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

// Hóa đơn khám của khách — userId luôn lấy từ JWT. API của admin nằm ở AdminController (/api/admin/invoices)
@RestController
@RequestMapping("/api/invoices")
@RequiredArgsConstructor
public class InvoiceController {

    private final InvoiceService invoiceService;
    private final PaymentService paymentService;
    private final JwtUtils jwtUtils;

    // GET /api/invoices/booking/BK-20261111-ABCD - hóa đơn của một lượt khám
    @GetMapping("/booking/{bookingCode}")
    public ResponseEntity<InvoiceResponse> getByBookingCode(
            @PathVariable String bookingCode,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(invoiceService.getInvoiceForCustomer(bookingCode, userId));
    }

    // POST /api/invoices/1/payment - tạo mã QR chuyển khoản cho hóa đơn
    @PostMapping("/{id}/payment")
    public ResponseEntity<PaymentLinkResponse> createPayment(
            @PathVariable Long id,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(paymentService.createInvoicePaymentLink(id, userId));
    }

    // GET /api/invoices/1/payment-status - frontend hỏi định kỳ xem đã nhận tiền chưa
    @GetMapping("/{id}/payment-status")
    public ResponseEntity<Map<String, String>> checkPaymentStatus(
            @PathVariable Long id,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(Map.of("status", paymentService.checkInvoicePaymentStatus(id, userId)));
    }
}
