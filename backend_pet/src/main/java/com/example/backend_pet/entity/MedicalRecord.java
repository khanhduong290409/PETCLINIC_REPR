package com.example.backend_pet.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "medical_records")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
@ToString
public class MedicalRecord extends BaseEntity {

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "appointment_id", nullable = false, unique = true)
    private Appointment appointment;

    @Column(columnDefinition = "TEXT")
    private String diagnosis; // Chẩn đoán

    @Column(columnDefinition = "TEXT")
    private String treatment; // Điều trị

    @Column(columnDefinition = "TEXT")
    private String prescription; // Đơn thuốc

    @Column(columnDefinition = "TEXT")
    private String notes; // Ghi chú của bác sĩ

    @Column(name = "follow_up_date")
    private LocalDate followUpDate; // Ngày tái khám

    // Ảnh bệnh án (X-quang, xét nghiệm,...) — bảng phụ tự tạo: medical_record_images
    @ElementCollection(fetch = FetchType.EAGER)
    @CollectionTable(
        name = "medical_record_images",
        joinColumns = @JoinColumn(name = "medical_record_id")
    )
    @Column(name = "image_url", columnDefinition = "TEXT")
    @Builder.Default
    private List<String> imageUrls = new ArrayList<>();

    // Đơn thuốc dạng danh sách các dòng thuốc — bảng phụ tự tạo: prescription_items.
    // Cột prescription (text) ở trên vẫn giữ để xem dữ liệu cũ và ghi chú đơn thuốc.
    // SUBSELECT: entity có 2 List EAGER, Hibernate không fetch join cùng lúc 2 "bag" được
    @ElementCollection(fetch = FetchType.EAGER)
    @CollectionTable(
        name = "prescription_items",
        joinColumns = @JoinColumn(name = "medical_record_id")
    )
    @Fetch(FetchMode.SUBSELECT)
    @Builder.Default
    private List<PrescriptionItem> prescriptionItems = new ArrayList<>();
}
// @ElementCollection là cách JPA lưu danh sách giá trị đơn giản (String, int...) 
// vào bảng phụ mà không cần tạo entity riêng — Hibernate tự lo toàn bộ SQL.
