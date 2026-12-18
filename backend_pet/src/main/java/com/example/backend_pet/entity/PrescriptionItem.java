package com.example.backend_pet.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.ToString;

// Một dòng thuốc trong đơn thuốc của bệnh án — lưu ở bảng phụ prescription_items (xem MedicalRecord)
@Embeddable
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
@ToString
public class PrescriptionItem {

    // Liên kết tới sản phẩm thuốc (category = medicine) nếu chọn từ danh mục; null nếu thuốc ngoài danh mục
    @Column(name = "product_id")
    private Long productId;

    // Tên thuốc lưu tại thời điểm kê đơn — vẫn giữ nguyên dù sản phẩm sau này đổi tên hoặc bị xóa
    @Column(name = "medicine_name", nullable = false)
    private String medicineName;

    // Số lượng phát cho chủ nuôi (viên, tuýp, chai...)
    @Column(name = "quantity")
    private Integer quantity;

    // Cách dùng: liều theo cân nặng, tần suất, số ngày, lưu ý... bác sĩ nhập tự do
    @Column(name = "usage_note", columnDefinition = "TEXT")
    private String usageNote;
}
