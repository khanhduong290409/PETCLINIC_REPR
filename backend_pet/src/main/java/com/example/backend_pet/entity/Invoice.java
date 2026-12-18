package com.example.backend_pet.entity;

import jakarta.persistence.*;
import lombok.*;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

// Hóa đơn khám: tự tạo khi lịch khám (1 bookingCode) chuyển sang COMPLETED.
// Gồm dịch vụ đã làm + thuốc trong danh mục đã phát cho tất cả pet của lượt đặt.
@Entity
@Table(name = "invoices")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Invoice extends BaseEntity {

    public enum PaymentStatus {
        PENDING, PAID
    }

    public enum PaymentMethod {
        CASH, QR
    }

    // HD{id} — không có dấu gạch ngang để ngân hàng không làm mất khi chuyển khoản (giống ORD{id} của đơn hàng)
    @Column(name = "invoice_number", unique = true, nullable = false)
    private String invoiceNumber;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    @Column(name = "booking_code", unique = true, nullable = false)
    private String bookingCode;

    @ElementCollection(fetch = FetchType.EAGER)
    @CollectionTable(name = "invoice_items", joinColumns = @JoinColumn(name = "invoice_id"))
    @Builder.Default
    private List<InvoiceItem> items = new ArrayList<>();

    @Column(name = "total_amount", nullable = false, precision = 12, scale = 2)
    private BigDecimal totalAmount;

    @Enumerated(EnumType.STRING)
    @Column(name = "payment_status", nullable = false)
    @Builder.Default
    private PaymentStatus paymentStatus = PaymentStatus.PENDING;

    // null khi chưa thanh toán
    @Enumerated(EnumType.STRING)
    @Column(name = "payment_method")
    private PaymentMethod paymentMethod;

    @Column(name = "paid_at")
    private LocalDateTime paidAt;
}
