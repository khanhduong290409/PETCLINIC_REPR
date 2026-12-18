package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.CartItemRequest;
import com.example.backend_pet.dto.CartResponse;
import com.example.backend_pet.service.CartService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

// userId luôn lấy từ JWT — không nhận từ URL để tránh sửa giỏ hàng của người khác
@RestController
@RequestMapping("/api/cart")
@RequiredArgsConstructor
public class CartController {

    private final CartService cartService;
    private final JwtUtils jwtUtils;

    // GET /api/cart - Lấy giỏ hàng của user
    @GetMapping
    public ResponseEntity<CartResponse> getCart(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(cartService.getCart(userId));
    }

    // POST /api/cart/items - Thêm sản phẩm vào giỏ
    @PostMapping("/items")
    public ResponseEntity<CartResponse> addItemToCart(
        @RequestHeader("Authorization") String authHeader,
        @Valid @RequestBody CartItemRequest request
    ) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        CartResponse cart = cartService.addItemToCart(
            userId,
            request.getProductId(),
            request.getQuantity()
        );
        return ResponseEntity.ok(cart);
    }

    // PUT /api/cart/items/{productId} - Cập nhật số lượng
    @PutMapping("/items/{productId}")
    public ResponseEntity<CartResponse> updateItemQuantity(
        @RequestHeader("Authorization") String authHeader,
        @PathVariable Long productId,
        @Valid @RequestBody CartItemRequest request
    ) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        CartResponse cart = cartService.updateItemQuantity(
            userId,
            productId,
            request.getQuantity()
        );
        return ResponseEntity.ok(cart);
    }

    // DELETE /api/cart/items/{productId} - Xóa sản phẩm
    @DeleteMapping("/items/{productId}")
    public ResponseEntity<CartResponse> removeItemFromCart(
        @RequestHeader("Authorization") String authHeader,
        @PathVariable Long productId
    ) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        CartResponse cart = cartService.removeItemFromCart(userId, productId);
        return ResponseEntity.ok(cart);
    }

    // DELETE /api/cart - Xóa toàn bộ giỏ hàng
    @DeleteMapping
    public ResponseEntity<Void> clearCart(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        cartService.clearCart(userId);
        return ResponseEntity.noContent().build();
    }
}
