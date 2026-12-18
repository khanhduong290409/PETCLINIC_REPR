package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.ReviewRequest;
import com.example.backend_pet.dto.ReviewResponse;
import com.example.backend_pet.service.ReviewService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/reviews")
@RequiredArgsConstructor
public class ReviewController {

    private final ReviewService reviewService;
    private final JwtUtils jwtUtils;

    @GetMapping
    public ResponseEntity<List<ReviewResponse>> getAllReviews() {
        return ResponseEntity.ok(reviewService.getAllReviews());
    }

    @PostMapping
    public ResponseEntity<ReviewResponse> createReview(
            @RequestBody ReviewRequest request,
            @RequestHeader("Authorization") String authHeader) {
        // userId lấy từ JWT, không tin giá trị trong body
        request.setUserId(jwtUtils.extractUserIdFromHeader(authHeader));
        return ResponseEntity.ok(reviewService.createReview(request));
    }

    // GET /api/reviews/me/booking-codes - các mã đặt lịch người đang đăng nhập đã đánh giá
    @GetMapping("/me/booking-codes")
    public ResponseEntity<List<String>> getReviewedBookingCodes(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(reviewService.getReviewedBookingCodes(userId));
    }
}
