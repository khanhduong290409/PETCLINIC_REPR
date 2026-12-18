package com.example.backend_pet.controller;

import com.example.backend_pet.dto.AuthResponse;
import com.example.backend_pet.dto.LoginRequest;
import com.example.backend_pet.dto.RegisterRequest;
import com.example.backend_pet.dto.VerifyEmailRequest;
import com.example.backend_pet.service.AuthService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    // POST /api/auth/register - Đăng ký
    //@Valid kích hoạt validation cho object được truyền vào - nó đọc các annotation như @NotBlank, @Email,... trên các field của DTO và kiểm tra trước khi cho vào method
    @PostMapping("/register")
    public ResponseEntity<AuthResponse> register(@Valid @RequestBody RegisterRequest request) {
        AuthResponse response = authService.register(request);

        // Đăng ký thành công = đã gửi mã xác minh (chưa có token, phải nhập mã ở /verify-email)
        if (Boolean.TRUE.equals(response.getNeedsVerification())) {
            return ResponseEntity.ok(response);
        }
        // Lỗi (email đã tồn tại)
        return ResponseEntity.badRequest().body(response);
    }

    // POST /api/auth/verify-email - { email, code } → đúng mã thì trả token như đăng nhập
    @PostMapping("/verify-email")
    public ResponseEntity<AuthResponse> verifyEmail(@Valid @RequestBody VerifyEmailRequest request) {
        AuthResponse response = authService.verifyEmail(request.getEmail(), request.getCode());
        if (response.getId() != null) {
            return ResponseEntity.ok(response);
        }
        return ResponseEntity.badRequest().body(response);
    }

    // POST /api/auth/resend-code - { email } → gửi mã mới (cách nhau tối thiểu 60 giây)
    @PostMapping("/resend-code")
    public ResponseEntity<AuthResponse> resendCode(@Valid @RequestBody VerifyEmailRequest request) {
        AuthResponse response = authService.resendCode(request.getEmail());
        if (Boolean.TRUE.equals(response.getNeedsVerification())) {
            return ResponseEntity.ok(response);
        }
        return ResponseEntity.badRequest().body(response);
    }

    // POST /api/auth/login - Đăng nhập
    @PostMapping("/login")
    public ResponseEntity<AuthResponse> login(@Valid @RequestBody LoginRequest request) {
        AuthResponse response = authService.login(request);

        // Có id = đăng nhập thành công; chưa xác minh email thì không có id, frontend đọc needsVerification
        if (response.getId() != null) {
            return ResponseEntity.ok(response);
        }
        // Nếu không có id = lỗi (sai email hoặc password)
        return ResponseEntity.badRequest().body(response);
    }
}
