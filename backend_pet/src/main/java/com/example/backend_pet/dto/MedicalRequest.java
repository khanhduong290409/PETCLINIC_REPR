package com.example.backend_pet.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.ToString;

import java.time.LocalDate;
import java.util.List;
@ToString
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MedicalRequest {
    private String diagnosis;
    private String treatment;
    private String prescription;
    private String notes;
    private LocalDate followUpDate;
    private List<String> imageUrls;
    private List<PrescriptionItemDto> prescriptionItems;
    // Dịch vụ thực tế đã làm cho pet (bác sĩ thêm / bớt so với lúc đặt). null = giữ nguyên
    private List<Long> serviceIds;
}
