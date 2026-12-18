package com.example.backend_pet.dto;

public record UserResponse(
        Long id,
        String fullName,
        String email,
        String phone,
        String role,
        String status,
        String avatarUrl   // null nếu không đăng nhập Google
) {}
