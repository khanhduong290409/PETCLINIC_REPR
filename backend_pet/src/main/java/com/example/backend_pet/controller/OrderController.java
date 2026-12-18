package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.OrderRequest;
import com.example.backend_pet.dto.OrderResponse;
import com.example.backend_pet.service.OrderService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

// userId luôn lấy từ JWT — không nhận từ URL/body để tránh xem đơn của người khác
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
public class OrderController {

    private final OrderService orderService;
    private final JwtUtils jwtUtils;

    // POST /api/orders - Tạo đơn hàng từ giỏ hàng
    @PostMapping
    public ResponseEntity<OrderResponse> createOrder(
            @RequestBody OrderRequest request,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        OrderResponse order = orderService.createOrderFromCart(
                userId,
                request.getShippingAddress(),
                request.getPaymentMethod(),
                request.getNotes(),
                request.getContactPhone()
        );
        return ResponseEntity.ok(order);
    }

    // GET /api/orders - Lấy danh sách đơn hàng của người đang đăng nhập
    @GetMapping
    public ResponseEntity<List<OrderResponse>> getOrders(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        List<OrderResponse> orders = orderService.getOrdersByUser(userId);
        return ResponseEntity.ok(orders);
    }

    // GET /api/orders/1 - Lấy chi tiết đơn hàng
    @GetMapping("/{orderId}")
    public ResponseEntity<OrderResponse> getOrderDetail(
            @PathVariable Long orderId,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        OrderResponse order = orderService.getOrderById(orderId, userId);
        return ResponseEntity.ok(order);
    }
}
