package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.MedicalRequest;
import com.example.backend_pet.dto.MedicalResponse;
import com.example.backend_pet.service.MedicalService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/medical")
@RequiredArgsConstructor
public class MedicalController  {
    private final MedicalService medicalService;
    private final JwtUtils jwtUtils;

    // Bác sĩ và admin xem được mọi bệnh án; khách chỉ xem bệnh án của mình (service kiểm tra)
    private boolean canViewAllRecords(String authHeader) {
        String role = jwtUtils.extractRole(authHeader.substring(7));
        return "DOCTOR".equals(role) || "ADMIN".equals(role);
    }

    @GetMapping("/{bookingCode}")
    public ResponseEntity<List<MedicalResponse>> getRecord(
            @PathVariable String bookingCode,
            @RequestHeader("Authorization") String authHeader) {
        Long viewerId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(medicalService.getRecord(bookingCode, viewerId, canViewAllRecords(authHeader)));
    }

    @GetMapping("/pet/{petId}")
    public ResponseEntity<List<MedicalResponse>> getRecordsByPet(
            @PathVariable Long petId,
            @RequestHeader("Authorization") String authHeader) {
        Long viewerId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(medicalService.getRecordsByPet(petId, viewerId, canViewAllRecords(authHeader)));
    }

    // Ghi bệnh án — SecurityConfig chỉ cho role DOCTOR, service kiểm tra thêm đúng bác sĩ được phân công
    @PostMapping("/{appointmentId}")
    public ResponseEntity<MedicalResponse> saveRecord(
            @PathVariable Long appointmentId,
            @RequestBody MedicalRequest medicalRequest,
            @RequestHeader("Authorization") String authHeader) {
        Long doctorId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(medicalService.saveRecord(appointmentId, doctorId, medicalRequest));
    }

}
