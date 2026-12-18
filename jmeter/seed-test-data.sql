-- Dữ liệu cho kịch bản JMeter. CHỈ chạy trên DB test riêng (petclinic_test).
-- Chạy lại được nhiều lần: mỗi lần xóa sạch dữ liệu nghiệp vụ rồi tạo lại từ đầu,
-- nên kết quả test không phụ thuộc lần chạy trước.
--
-- Cách chạy (backend phải khởi động 1 lần trước để Hibernate tạo bảng):
--   psql -U postgres -h localhost -d petclinic_test -f jmeter/seed-test-data.sql

\set ON_ERROR_STOP on
-- File lưu UTF-8; trên Windows psql mặc định đọc theo bảng mã của console → tên tiếng Việt bị vỡ
\encoding UTF8

-- Chặn chạy nhầm vào DB thật
DO $$
BEGIN
    IF current_database() <> 'petclinic_test' THEN
        RAISE EXCEPTION 'Chỉ được chạy trên petclinic_test, đang ở %', current_database();
    END IF;
END $$;

-- pgcrypto để băm mật khẩu bằng BCrypt ($2a$) — BCryptPasswordEncoder của Spring đọc được
CREATE EXTENSION IF NOT EXISTS pgcrypto;

BEGIN;

-- Xóa dữ liệu nghiệp vụ của lần chạy trước (giữ admin, bác sĩ do DataLoader tạo)
TRUNCATE appointment_services, appointments, medical_record_images, medical_records,
         prescription_items, invoice_items, invoices, notifications,
         cart_items, carts, order_items, orders, reviews, product_reviews,
         time_slots, clinic_settings, pets, products, pet_services
         RESTART IDENTITY CASCADE;

DELETE FROM users WHERE email LIKE 'jm\_%@test.local';

-- ===== Tài khoản test — mật khẩu chung: Test@123 =====
-- email_verified = true: tài khoản đã xác minh, đăng nhập bình thường
INSERT INTO users (email, password, full_name, phone, role, status, email_verified, created_at)
SELECT email, crypt('Test@123', gen_salt('bf', 10)), full_name, phone, role, 'ACTIVE', verified, now()
FROM (VALUES
    ('jm_user_a@test.local',     'JM Khách A',           '0900000001', 'USER',   true),
    ('jm_user_b@test.local',     'JM Khách B',           '0900000002', 'USER',   true),
    ('jm_doctor2@test.local',    'JM Bác sĩ 2',          '0900000003', 'DOCTOR', true),
    ('jm_unverified@test.local', 'JM Chưa xác minh',     '0900000004', 'USER',   false)
) AS seed(email, full_name, phone, role, verified);

-- 10 tài khoản cho test đặt lịch đồng thời và test tải
INSERT INTO users (email, password, full_name, phone, role, status, email_verified, created_at)
SELECT format('jm_load_%s@test.local', lpad(n::text, 2, '0')),
       crypt('Test@123', gen_salt('bf', 10)),
       format('JM Tải %s', n),
       format('09100000%s', lpad(n::text, 2, '0')),
       'USER', 'ACTIVE', true, now()
FROM generate_series(1, 10) AS n;

-- Mỗi tài khoản khách 1 con chó (đặt lịch cần pet của chính mình)
INSERT INTO pets (user_id, name, species, gender, breed, age, weight, created_at)
SELECT id, 'JM Pet ' || split_part(email, '@', 1), 'DOG', 'MALE', 'Poodle', 24, 5.0, now()
FROM users
WHERE email LIKE 'jm\_user\_%@test.local' OR email LIKE 'jm\_load\_%@test.local'
ORDER BY id;

-- ===== Danh mục =====
INSERT INTO pet_services (title, description, price, duration, category, created_at) VALUES
    ('JM Khám tổng quát', 'Dịch vụ test JMeter', 150000, 30, 'medical', now()),
    ('JM Xét nghiệm máu', 'Dịch vụ test JMeter', 250000, 30, 'medical', now());

INSERT INTO products (name, price, category, stock, description, created_at) VALUES
    ('JM Thuốc bán tự do', 50000, 'medicine',     100, 'Thuốc test JMeter', now()),
    ('JM Thuốc kê đơn',    20000, 'prescription',  10, 'Thuốc test JMeter', now());

COMMIT;

-- In lại để kiểm tra nhanh
SELECT email, role, email_verified FROM users ORDER BY id;
SELECT id, name, category, stock, price FROM products ORDER BY id;
