package com.example.backend_pet.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class InvoiceResponse {
    private Long id;
    private String invoiceNumber;
    private String bookingCode;
    private String customerName;
    private String customerPhone;
    private List<Item> items;
    private BigDecimal totalAmount;
    private String paymentStatus;   // PENDING | PAID
    private String paymentMethod;   // CASH | QR | null
    private LocalDateTime createdAt;
    private LocalDateTime paidAt;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Item {
        private String petName;
        private String itemType;    // SERVICE | MEDICINE
        private String name;
        private Integer quantity;
        private BigDecimal unitPrice;
        private BigDecimal amount;  // quantity × unitPrice
    }
}
