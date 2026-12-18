package com.example.backend_pet.repository;

import com.example.backend_pet.entity.Invoice;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface InvoiceRepository extends JpaRepository<Invoice, Long> {

    Optional<Invoice> findByBookingCode(String bookingCode);

    boolean existsByBookingCode(String bookingCode);

    List<Invoice> findAllByOrderByCreatedAtDesc();

    List<Invoice> findByPaymentStatus(Invoice.PaymentStatus paymentStatus);

    // Webhook SePay: tìm hóa đơn chưa thanh toán theo số hóa đơn trong nội dung chuyển khoản
    Optional<Invoice> findByInvoiceNumberAndPaymentStatus(String invoiceNumber, Invoice.PaymentStatus paymentStatus);
}
