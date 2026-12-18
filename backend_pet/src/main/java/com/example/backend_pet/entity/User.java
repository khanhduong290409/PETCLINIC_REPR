package com.example.backend_pet.entity;

import jakarta.persistence.*;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.*;

import java.time.LocalDateTime;

@Entity
@Table(name = "users")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class User extends BaseEntity {

    @NotBlank
    @Email
    @Column(unique = true, nullable = false)
    private String email;

    @NotBlank
    @Size(min = 6)
    @Column(nullable = false)
    private String password;

    @NotBlank
    @Column(name = "full_name", nullable = false)
    private String fullName;

    private String phone;

    private String address;

    // Ảnh đại diện lấy từ Google khi đăng nhập Google; tài khoản đăng ký thường để null (frontend hiện icon)
    @Column(name = "avatar_url", length = 500)
    private String avatarUrl;

    // ===== Xác minh email khi đăng ký (mã OTP 6 số) =====
    // Cho phép null vì ddl-auto=update không thêm được cột NOT NULL vào bảng đã có dữ liệu.
    // null = tài khoản tạo trước khi có chức năng này → coi như đã xác minh.
    @Column(name = "email_verified")
    private Boolean emailVerified;

    // Hash BCrypt của mã — không lưu mã thô
    @Column(name = "verification_code")
    private String verificationCode;

    @Column(name = "verification_expires_at")
    private LocalDateTime verificationExpiresAt;

    // Lúc gửi mã gần nhất — chặn bấm "Gửi lại" liên tục
    @Column(name = "verification_sent_at")
    private LocalDateTime verificationSentAt;

    // Số lần nhập sai mã hiện tại
    @Column(name = "verification_attempts")
    private Integer verificationAttempts;

    // Chỉ false mới là chưa xác minh (null = tài khoản cũ)
    public boolean needsEmailVerification() {
        return Boolean.FALSE.equals(emailVerified);
    }

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    @Builder.Default
    private Role role = Role.USER;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    @Builder.Default
    private Status status = Status.ACTIVE;

    public enum Role {
        USER, ADMIN, DOCTOR
    }

    public enum Status {
        ACTIVE, INACTIVE
    }
}
