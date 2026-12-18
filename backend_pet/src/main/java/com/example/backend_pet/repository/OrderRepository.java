package com.example.backend_pet.repository;

import com.example.backend_pet.entity.Order;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface OrderRepository extends JpaRepository<Order, Long> {

    List<Order> findByUserIdOrderByCreatedAtDesc(Long userId);

    List<Order> findAllByOrderByCreatedAtDesc();

    boolean existsByOrderNumber(String orderNumber);

    Optional<Order> findByOrderNumberAndPaymentStatus(String orderNumber, Order.PaymentStatus paymentStatus);

    // User đã từng mua sản phẩm này trong một đơn ở trạng thái cho trước chưa (dùng cho đánh giá: chỉ đơn DELIVERED)
    @Query("SELECT COUNT(oi) > 0 FROM OrderItem oi "
            + "WHERE oi.order.user.id = :userId AND oi.product.id = :productId AND oi.order.status = :status")
    boolean existsPurchasedProduct(
            @Param("userId") Long userId,
            @Param("productId") Long productId,
            @Param("status") Order.OrderStatus status);
}
