package com.example.backend_pet.entity;

import jakarta.persistence.*;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import lombok.*;

import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Product extends BaseEntity {

    // Thuốc bán tự do: khách mua online được
    public static final String CATEGORY_MEDICINE = "medicine";
    // Thuốc kê đơn: chỉ bác sĩ kê khi khám, khách không tự mua online
    public static final String CATEGORY_PRESCRIPTION = "prescription";

    @NotBlank
    @Column(nullable = false)
    private String name;

    @NotNull
    @Column(nullable = false, precision = 10, scale = 2)
    private BigDecimal price;

    @Column(name = "image_url")
    private String imageUrl;

    @NotBlank
    @Column(nullable = false)
    private String category;

    @NotNull
    @PositiveOrZero
    @Column(nullable = false)
    @Builder.Default
    private Integer stock = 0;

    @Column(columnDefinition = "TEXT")
    private String description;

    private String brand;

    private String weight;

    private String volume;

    private String material;

    // Không đặt tên kiểu getter (isXxx) để Jackson không tự thêm field này vào JSON
    public boolean requiresPrescription() {
        return CATEGORY_PRESCRIPTION.equals(category);
    }

    // Thuộc danh mục thuốc (bán tự do hoặc kê đơn) — bác sĩ chỉ được kê các sản phẩm này
    public boolean belongsToMedicineCatalog() {
        return CATEGORY_MEDICINE.equals(category) || CATEGORY_PRESCRIPTION.equals(category);
    }
}
