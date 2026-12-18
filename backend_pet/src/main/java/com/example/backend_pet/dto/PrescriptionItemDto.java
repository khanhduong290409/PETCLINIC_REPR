package com.example.backend_pet.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionItemDto {
    private Long productId;      // null nếu thuốc ngoài danh mục
    private String medicineName;
    private Integer quantity;
    private String usageNote;
}
