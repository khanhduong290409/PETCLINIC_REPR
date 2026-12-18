package com.example.backend_pet.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

// Dùng cho cả xác minh mã (có code) và gửi lại mã (chỉ cần email)
@Data
public class VerifyEmailRequest {
    @NotBlank
    @Email
    private String email;

    private String code;
}
