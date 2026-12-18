package com.example.backend_pet.service;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.AuthResponse;
import com.example.backend_pet.dto.LoginRequest;
import com.example.backend_pet.dto.RegisterRequest;
import com.example.backend_pet.entity.User;
import com.example.backend_pet.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtUtils jwtUtils;
    private final EmailVerificationService emailVerificationService;

    // Đăng ký xong CHƯA đăng nhập ngay: gửi mã OTP về email, xác minh xong mới trả token (xem verifyEmail)
    public AuthResponse register(RegisterRequest request) {
        User existing = userRepository.findByEmail(request.getEmail()).orElse(null);
        if (existing != null && !existing.needsEmailVerification()) {
            return AuthResponse.builder()
                    .message("Email đã được sử dụng")
                    .build();
        }

        User user;
        if (existing != null) {
            // Đã đăng ký nhưng chưa xác minh (vd lỡ đóng trang nhập mã) → cập nhật thông tin mới, gửi lại mã
            user = existing;
            user.setPassword(passwordEncoder.encode(request.getPassword()));
            user.setFullName(request.getFullName());
            user.setPhone(request.getPhone());
        } else {
            user = User.builder()
                    .email(request.getEmail())
                    .password(passwordEncoder.encode(request.getPassword()))//hashpassword cùng salt
                    .fullName(request.getFullName())
                    .phone(request.getPhone())
                    .emailVerified(false)
                    .build();
        }
        User savedUser = userRepository.save(user);

        String sendError = emailVerificationService.sendNewCode(savedUser);
        String message = "Đã gửi mã xác minh tới " + savedUser.getEmail();
        if (sendError != null) {
            message = sendError; // vừa gửi mã chưa tới 60 giây — mã cũ vẫn dùng được
        }
        return needsVerificationResponse(savedUser.getEmail(), message);
    }

    public AuthResponse login(LoginRequest request) {
        User user = userRepository.findByEmail(request.getEmail()).orElse(null);

        if (user == null) {
            return AuthResponse.builder()
                    .message("Email không tồn tại")
                    .build();
        }

        //matches thực hiện việc tách salt từ encode password và sau đó mã hoá password request rồi đem đi so sánh với password db
        if (!passwordEncoder.matches(request.getPassword(), user.getPassword())) {
            return AuthResponse.builder()
                    .message("Sai mật khẩu")
                    .build();
        }

        if (user.getStatus() == User.Status.INACTIVE) {
            return AuthResponse.builder()
                    .message("Tài khoản đã bị khóa. Vui lòng liên hệ admin.")
                    .build();
        }

        // Đúng mật khẩu nhưng chưa xác minh email → gửi mã (nếu đã qua 60 giây) và chuyển sang trang nhập mã
        if (user.needsEmailVerification()) {
            emailVerificationService.sendNewCode(user);
            return needsVerificationResponse(user.getEmail(),
                    "Email chưa được xác minh. Vui lòng nhập mã đã gửi tới " + user.getEmail());
        }

        return loggedInResponse(user, "Đăng nhập thành công");
    }

    // POST /api/auth/verify-email — đúng mã thì đăng nhập luôn (trả token)
    public AuthResponse verifyEmail(String email, String code) {
        User user = userRepository.findByEmail(email).orElse(null);
        if (user == null) {
            return AuthResponse.builder().message("Email không tồn tại").build();
        }
        String error = emailVerificationService.verify(user, code);
        if (error != null) {
            return AuthResponse.builder().message(error).needsVerification(true).email(email).build();
        }
        return loggedInResponse(user, "Xác minh email thành công");
    }

    // POST /api/auth/resend-code
    public AuthResponse resendCode(String email) {
        User user = userRepository.findByEmail(email).orElse(null);
        if (user == null || !user.needsEmailVerification()) {
            return AuthResponse.builder().message("Tài khoản không cần xác minh").build();
        }
        String error = emailVerificationService.sendNewCode(user);
        if (error != null) {
            return needsVerificationResponse(email, error);
        }
        return needsVerificationResponse(email, "Đã gửi mã mới tới " + email);
    }

    private AuthResponse needsVerificationResponse(String email, String message) {
        return AuthResponse.builder()
                .email(email)
                .needsVerification(true)
                .message(message)
                .build();
    }

    private AuthResponse loggedInResponse(User user, String message) {
        String token = jwtUtils.generateToken(user);
        return AuthResponse.builder()
                .id(user.getId())
                .email(user.getEmail())
                .fullName(user.getFullName())
                .phone(user.getPhone())
                .role(user.getRole().name())
                .avatarUrl(user.getAvatarUrl())
                .token(token)
                .message(message)
                .build();
    }
}
