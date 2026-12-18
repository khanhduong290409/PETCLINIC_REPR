package com.example.backend_pet.service;

import com.example.backend_pet.entity.User;
import com.example.backend_pet.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.web.util.HtmlUtils;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.LocalDateTime;

// Xác minh email khi đăng ký bằng mã OTP 6 số gửi qua mail (Brevo)
@Service
@RequiredArgsConstructor
public class EmailVerificationService {

    private static final int CODE_VALID_MINUTES = 10;
    private static final int RESEND_COOLDOWN_SECONDS = 60;
    private static final int MAX_WRONG_ATTEMPTS = 5;

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final EmailService emailService;
    private final SecureRandom random = new SecureRandom();

    // Tạo mã mới, lưu hash, gửi mail. Trả về null nếu gửi được, hoặc câu báo lỗi (đang trong 60 giây chờ).
    public String sendNewCode(User user) {
        Integer waitSeconds = secondsUntilCanResend(user);
        if (waitSeconds != null) {
            return "Vui lòng đợi " + waitSeconds + " giây rồi gửi lại mã";
        }

        String code = String.format("%06d", random.nextInt(1_000_000)); // 000000 → 999999
        LocalDateTime now = LocalDateTime.now();
        user.setVerificationCode(passwordEncoder.encode(code));
        user.setVerificationExpiresAt(now.plusMinutes(CODE_VALID_MINUTES));
        user.setVerificationSentAt(now);
        user.setVerificationAttempts(0);
        userRepository.save(user);

        if (!emailService.isConfigured()) {
            // Máy dev chưa có Brevo: in mã ra log để vẫn test được luồng đăng ký
            System.out.println("[DEV] Chưa cấu hình Brevo — mã xác minh của " + user.getEmail() + ": " + code);
            return null;
        }
        emailService.sendEmail(user.getEmail(), user.getFullName(),
                "[PawCare] Mã xác minh email: " + code, buildCodeHtml(user.getFullName(), code));
        return null;
    }

    // Trả về null nếu đúng mã (đã đánh dấu xác minh), hoặc câu báo lỗi tiếng Việt
    public String verify(User user, String code) {
        if (!user.needsEmailVerification()) {
            return null; // đã xác minh rồi → coi như thành công
        }
        if (user.getVerificationCode() == null) {
            return "Mã đã bị hủy, vui lòng bấm \"Gửi lại mã\"";
        }
        if (LocalDateTime.now().isAfter(user.getVerificationExpiresAt())) {
            return "Mã đã hết hạn, vui lòng bấm \"Gửi lại mã\"";
        }

        String trimmedCode = code != null ? code.trim() : "";
        if (!passwordEncoder.matches(trimmedCode, user.getVerificationCode())) {
            int attempts = user.getVerificationAttempts() != null ? user.getVerificationAttempts() + 1 : 1;
            user.setVerificationAttempts(attempts);
            // Sai quá 5 lần → hủy mã, chống dò thử 1.000.000 tổ hợp
            if (attempts >= MAX_WRONG_ATTEMPTS) {
                user.setVerificationCode(null);
                userRepository.save(user);
                return "Bạn đã nhập sai " + MAX_WRONG_ATTEMPTS + " lần, mã đã bị hủy. Vui lòng bấm \"Gửi lại mã\"";
            }
            userRepository.save(user);
            return "Mã không đúng, bạn còn " + (MAX_WRONG_ATTEMPTS - attempts) + " lần thử";
        }

        user.setEmailVerified(true);
        user.setVerificationCode(null);
        user.setVerificationExpiresAt(null);
        user.setVerificationAttempts(null);
        userRepository.save(user);
        return null;
    }

    // null = gửi được ngay; ngược lại là số giây còn phải chờ
    private Integer secondsUntilCanResend(User user) {
        if (user.getVerificationSentAt() == null) {
            return null;
        }
        long elapsed = Duration.between(user.getVerificationSentAt(), LocalDateTime.now()).getSeconds();
        if (elapsed >= RESEND_COOLDOWN_SECONDS) {
            return null;
        }
        return (int) (RESEND_COOLDOWN_SECONDS - elapsed);
    }

    private String buildCodeHtml(String fullName, String code) {
        return "<div style=\"font-family: Arial, sans-serif; font-size: 15px; color: #333;\">"
                + "<p>Xin chào <b>" + HtmlUtils.htmlEscape(fullName, "UTF-8") + "</b>,</p>"
                + "<p>Mã xác minh email tài khoản PawCare của bạn là:</p>"
                + "<p style=\"font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #0369a1;\">" + code + "</p>"
                + "<p>Mã có hiệu lực trong " + CODE_VALID_MINUTES + " phút. Không chia sẻ mã này cho bất kỳ ai.</p>"
                + "<p>Nếu bạn không đăng ký tài khoản PawCare, hãy bỏ qua email này.</p>"
                + "<p>Trân trọng,<br>Phòng khám thú y PawCare</p>"
                + "</div>";
    }
}
