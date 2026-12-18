package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.ProductReviewRequest;
import com.example.backend_pet.dto.ProductReviewResponse;
import com.example.backend_pet.service.ProductReviewService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/product-reviews")
@RequiredArgsConstructor
public class ProductReviewController {

    private final ProductReviewService productReviewService;
    private final JwtUtils jwtUtils;

    @GetMapping("/product/{productId}")
    public ResponseEntity<List<ProductReviewResponse>> getReviewsByProduct(@PathVariable Long productId) {
        return ResponseEntity.ok(productReviewService.getReviewsByProduct(productId));
    }

    @PostMapping
    public ResponseEntity<ProductReviewResponse> createReview(
            @RequestBody ProductReviewRequest request,
            @RequestHeader("Authorization") String authHeader) {
        // userId lấy từ JWT, không tin giá trị trong body
        request.setUserId(jwtUtils.extractUserIdFromHeader(authHeader));
        return ResponseEntity.ok(productReviewService.createReview(request));
    }

    // GET /api/product-reviews/me/product-ids - các sản phẩm người đang đăng nhập đã đánh giá
    @GetMapping("/me/product-ids")
    public ResponseEntity<List<Long>> getReviewedProductIds(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(productReviewService.getReviewedProductIds(userId));
    }
}
