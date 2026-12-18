# Kiểm thử PawCare bằng Apache JMeter

Kết quả các lần chạy và nhận xét: [`docs/web-features/TEST-REPORT.md`](../docs/web-features/TEST-REPORT.md).

| File | Nội dung |
|---|---|
| `pawcare-functional.jmx` | 25 test case nghiệp vụ + phân quyền (đăng nhập, 401/403, dữ liệu người khác, thuốc kê đơn, khung giờ đầy, luồng khám → hóa đơn → trừ kho → thu tiền → doanh thu) |
| `pawcare-concurrency.jmx` | N khách đặt cùng lúc 1 khung giờ còn 1 chỗ → đúng 1 người đặt được |
| `pawcare-load.jmx` | Hiệu năng: xem sản phẩm, dịch vụ, giờ trống, lịch của tôi với 10 / 50 / 100 người dùng |
| `seed-test-data.sql` | Tạo tài khoản, pet, dịch vụ, thuốc dùng cho test (xóa sạch dữ liệu nghiệp vụ trước) |
| `users.csv` | 10 tài khoản `jm_load_*` cho test đồng thời và test tải |
| `pawcare.properties` | Ép JMeter đọc response bằng UTF-8 (backend không gửi `charset`) |

## 1. Chuẩn bị (một lần)

1. Cài JMeter 5.6.3: tải bản zip ở https://jmeter.apache.org/download_jmeter.cgi, giải nén (máy dev: `D:\tools\apache-jmeter-5.6.3`). Cần Java 8+.
2. Tạo DB test riêng trên Postgres local — **không chạy trên Neon**, vì seed xóa sạch dữ liệu nghiệp vụ:
   ```powershell
   psql -U postgres -h localhost -c "CREATE DATABASE petclinic_test;"
   ```
3. Chạy backend trỏ vào DB test (giống `run-local.ps1`, thêm dòng datasource; tắt log SQL để số đo không bị nhiễu):
   ```powershell
   $env:SPRING_DATASOURCE_URL = "jdbc:postgresql://localhost:5432/petclinic_test"
   $env:SPRING_JPA_SHOW_SQL = "false"
   $env:LOGGING_LEVEL_ORG_HIBERNATE_SQL = "INFO"
   $env:LOGGING_LEVEL_ORG_HIBERNATE_TYPE_DESCRIPTOR_SQL_BASICBINDER = "INFO"
   .\run-local.ps1
   ```
   Lần đầu khởi động, Hibernate tự tạo bảng và `DataLoader` tạo `admin@petclinic.com` / `doctor@petclinic.com`.

## 2. Chạy

**Trước mỗi lần chạy**, seed lại dữ liệu (kịch bản dùng khung giờ, tồn kho cố định):

```powershell
cd jmeter
$env:PGCLIENTENCODING = "UTF8"   # BẮT BUỘC: thiếu dòng này psql đọc file theo bảng mã Windows → tên tiếng Việt bị vỡ, JMeter không tìm thấy sản phẩm/dịch vụ
psql -U postgres -h localhost -d petclinic_test -f seed-test-data.sql
```
Kiểm tra: kết quả in ra phải có `JM Thuốc kê đơn` đúng dấu, không phải `JM Thuá»‘c...`.

Luôn mở JMeter kèm `-q pawcare.properties`.

**Giao diện (để xem / chụp ảnh):**
```powershell
D:\tools\apache-jmeter-5.6.3\bin\jmeter.bat -q pawcare.properties -t pawcare-functional.jmx
```
Bấm ▶, xem kết quả ở *View Results Tree* (xanh = đạt, đỏ = lỗi, tab *Assertion result* ghi lý do).

**Dòng lệnh (để lấy số liệu + report HTML):**
```powershell
$JM = "D:\tools\apache-jmeter-5.6.3\bin\jmeter.bat"

# Nghiệp vụ
& $JM -n -q pawcare.properties -t pawcare-functional.jmx -l results/functional.jtl -e -o results/report-functional

# Đồng thời (đổi số người bằng -Jusers)
& $JM -n -q pawcare.properties -t pawcare-concurrency.jmx -Jusers=10 -l results/concurrency.jtl

# Hiệu năng — chạy lần lượt 3 mức
foreach ($u in 10, 50, 100) {
  & $JM -n -q pawcare.properties -t pawcare-load.jmx -Jusers=$u -Jrampup=30 -Jduration=120 `
        -l results/load-$u.jtl -e -o results/report-$u
}
```
Mở `results/report-50/index.html` để xem biểu đồ: thời gian phản hồi, throughput, p90/p95/p99, tỉ lệ lỗi.
Thư mục `-o` phải chưa tồn tại (xóa đi trước khi chạy lại).

**Chạy lên server đã deploy (Render)** — chỉ phần không cần đăng nhập, vì tài khoản `jm_*` chỉ có ở DB test:
```powershell
& $JM -n -q pawcare.properties -t pawcare-load.jmx -Jprotocol=https -Jhost=<ten-app>.onrender.com -Jport=443 `
      -Jauth=false -Jusers=10 -Jrampup=10 -Jduration=60 -l results/render.jtl -e -o results/report-render
```
Render free ngủ sau 15 phút không dùng → mở web 1 lần cho "thức" trước khi đo.

## 3. Tham số

| Tham số | Mặc định | Dùng cho |
|---|---|---|
| `-Jhost`, `-Jport`, `-Jprotocol` | `localhost`, `8080`, `http` | tất cả |
| `-Jusers` | 10 | concurrency, load |
| `-Jrampup`, `-Jduration` (giây) | 30, 120 | load |
| `-Jauth=false` | `true` | load: bỏ phần cần đăng nhập |
| `-JslotTime` | `11:00` | concurrency: khung giờ tranh nhau (ngày = hôm nay + 3) |

## 4. Tài khoản test (mật khẩu `Test@123`)

| Email | Vai trò |
|---|---|
| `jm_user_a@test.local`, `jm_user_b@test.local` | khách A, B (mỗi người 1 pet) |
| `jm_doctor2@test.local` | bác sĩ không được phân công |
| `jm_unverified@test.local` | khách chưa xác minh email |
| `jm_load_01..10@test.local` | test đồng thời / tải |
| `admin@petclinic.com` / `admin123`, `doctor@petclinic.com` / `doctor123` | do `DataLoader` tạo |
