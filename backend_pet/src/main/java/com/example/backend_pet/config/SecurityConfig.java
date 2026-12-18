package com.example.backend_pet.config;

import java.util.List;

import jakarta.servlet.DispatcherType;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import com.example.backend_pet.oauth2.CustomOAuth2UserService;
import com.example.backend_pet.oauth2.OAuth2SuccessHandler;

import lombok.RequiredArgsConstructor;

@Configuration
@EnableWebSecurity
@RequiredArgsConstructor
public class SecurityConfig {

    private final CustomOAuth2UserService customOAuth2UserService;
    private final OAuth2SuccessHandler oAuth2SuccessHandler;
    private final JwtUtils jwtUtils;

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .csrf(c -> c.disable())
            .cors(c -> c.configurationSource(corsConfigurationSource()))
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .addFilterBefore(new JwtAuthFilter(jwtUtils), UsernamePasswordAuthenticationFilter.class)
            //UsernamePasswordAuthenticationFilter fitler này xử lí với form truyền thông bằng submit form còn project mình dùng api 
            //nhưng đây là filter mặc định của spring nên ta chỉ viết chứ thực chất filter này không có tác dụng gì

            //.authorizeHttpRequests nó sẽ tự động SecurityContextHolder.getContext().getAuthentication() để lấy authentication để lọc request thoả yêu cầu
            .authorizeHttpRequests(a -> a
                // SSE thông báo (/api/notifications/stream) gửi dữ liệu qua lượt dispatch ASYNC; JwtAuthFilter không chạy lại
                // ở lượt đó nên nếu không mở ra, Spring Security sẽ chặn giữa chừng. Lượt REQUEST đầu tiên vẫn đã kiểm tra JWT.
                .dispatcherTypeMatchers(DispatcherType.ASYNC, DispatcherType.ERROR).permitAll()
                .requestMatchers("/api/auth/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                // API của bác sĩ và ghi bệnh án — chỉ role DOCTOR. Đọc bệnh án (GET) khách vẫn dùng nên chưa chặn ở đây
                .requestMatchers("/api/doctor/**").hasRole("DOCTOR")
                .requestMatchers(org.springframework.http.HttpMethod.POST, "/api/medical/**").hasRole("DOCTOR")
                .requestMatchers("/oauth2/**", "/login/**").permitAll()
                // Health check cho UptimeRobot ping giu Render va Neon DB song
                .requestMatchers("/api/health").permitAll()
                // Webhook SePay — không có JWT, tự bảo vệ bằng API key riêng trong PaymentService
                .requestMatchers("/api/payment/webhook").permitAll()
                // Danh sách "đã đánh giá" của chính mình — cần JWT, phải đặt trước luật mở GET reviews bên dưới
                .requestMatchers("/api/reviews/me/**", "/api/product-reviews/me/**").authenticated()
                // Public GET — khách chưa đăng nhập vẫn xem được
                .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/products/**").permitAll()
                .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/services/**").permitAll()
                .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/reviews/**").permitAll()
                .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/product-reviews/**").permitAll()
                // Thêm/sửa/xóa sản phẩm, thuốc, dịch vụ — chỉ ADMIN (các method còn lại sau khi GET đã mở ở trên)
                .requestMatchers("/api/products/**", "/api/services/**").hasRole("ADMIN")
                // AI symptoms list — public (frontend load danh sách triệu chứng)
                .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/ai/symptoms").permitAll()
                .anyRequest().authenticated()
                //từ chối request và trả về lỗi với các request còn lại
                // Tất cả còn lại phải đăng nhập(check trong SecurityContextHolder.getContext() có lưu auth không nếu có thì cho qua, không thì ném lỗi )
            )
            // API chưa đăng nhập (thiếu / sai token) → 401. Không có dòng này, oauth2Login mặc định trả 302
            // chuyển sang trang đăng nhập Google, fetch của frontend đi theo redirect và dính lỗi CORS.
            .exceptionHandling(e -> e.defaultAuthenticationEntryPointFor(
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                PathPatternRequestMatcher.withDefaults().matcher("/api/**")))
            //o là 1 object duy nhất — OAuth2LoginConfigurer
            .oauth2Login(o -> o.userInfoEndpoint
                (u -> u.userService(customOAuth2UserService))
                .successHandler(oAuth2SuccessHandler));
        //.userService(customOAuth2UserService) → Sau khi Google xác thực xong, gọi CustomOAuth2UserService để lấy/lưu thông tin user
        //.successHandler(oAuth2SuccessHandler) → Đăng nhập thành công thì làm gì (thường là tạo JWT rồi redirect về React)
            
        return http.build();
    }

    public CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        String frontendUrl = System.getenv("FRONTEND_URL") != null ? System.getenv("FRONTEND_URL") : "http://localhost:5173";
        config.setAllowedOrigins(List.of("http://localhost:5173", frontendUrl));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"));
        config.setAllowedHeaders(List.of("*"));
        config.setAllowCredentials(true);
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}