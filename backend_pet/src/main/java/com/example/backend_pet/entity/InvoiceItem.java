package com.example.backend_pet.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.math.BigDecimal;

// Một dòng trong hóa đơn khám — lưu ở bảng phụ invoice_items (xem Invoice).
// Tên và đơn giá chụp lại lúc lập hóa đơn: sau này dịch vụ / thuốc đổi giá thì hóa đơn cũ vẫn đúng.
@Embeddable
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class InvoiceItem {

    public enum ItemType {
        SERVICE, MEDICINE
    }

    @Column(name = "pet_name")
    private String petName;

    @Enumerated(EnumType.STRING)
    @Column(name = "item_type", nullable = false)
    private ItemType itemType;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    @Column(name = "unit_price", nullable = false, precision = 10, scale = 2)
    private BigDecimal unitPrice;
}
