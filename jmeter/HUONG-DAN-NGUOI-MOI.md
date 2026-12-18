# Kiểm thử PawCare bằng JMeter: tổng hợp và hướng dẫn cho người mới

> Kết quả chi tiết: [`docs/web-features/TEST-REPORT.md`](../docs/web-features/TEST-REPORT.md). Lệnh chạy: [`README.md`](README.md).

---

## Phần A. Những việc đã làm

### A1. File tạo mới

| File | Làm gì |
|---|---|
| `jmeter/pawcare-functional.jmx` | Kịch bản **nghiệp vụ và phân quyền**: 25 test case (TC01–TC25), 43 request. Gồm đăng nhập sai, gọi API không có token, khách gọi API admin/bác sĩ, xem dữ liệu người khác, thuốc kê đơn, khung giờ đầy, rồi luồng khám → hóa đơn → trừ kho → thu tiền → doanh thu |
| `jmeter/pawcare-concurrency.jmx` | Kịch bản **đồng thời**: 10 (hoặc 30) khách bấm đặt cùng lúc vào khung giờ chỉ còn 1 chỗ, kiểm tra đúng 1 người đặt được |
| `jmeter/pawcare-load.jmx` | Kịch bản **hiệu năng**: 10 / 50 / 100 người dùng xem sản phẩm, dịch vụ, giờ trống, lịch của tôi; đo thời gian phản hồi |
| `jmeter/seed-test-data.sql` | Xóa dữ liệu cũ rồi tạo tài khoản, pet, dịch vụ, thuốc cho test. Chỉ chạy được trên DB `petclinic_test` |
| `jmeter/users.csv` | 10 tài khoản `jm_load_01..10` để JMeter chia cho 10 "người dùng ảo" |
| `jmeter/pawcare.properties` | Ép JMeter đọc response bằng UTF-8, nếu không tiếng Việt bị vỡ |
| `jmeter/README.md` | Cách cài, cách seed, lệnh chạy, tham số, tài khoản test |
| `jmeter/HUONG-DAN-NGUOI-MOI.md` | File này |
| `backend_pet/src/test/resources/application.properties` | Cấu hình H2 (DB trong bộ nhớ) để `mvnw test` chạy được mà không cần Postgres |
| `docs/web-features/TEST-REPORT.md` | Báo cáo kiểm thử: môi trường, bảng 25 TC, kết quả đồng thời, bảng hiệu năng, nhận xét |

### A2. File sửa

| File | Sửa gì |
|---|---|
| `backend_pet/.../config/SecurityConfig.java` | **Sửa lỗi thật do JMeter phát hiện**: gọi API không có token trước đây bị trả 302 chuyển sang trang Google, giờ trả 401 |
| `docs/web-features/SECURITY-FIXES.md` | Thêm mục 6 ghi lại lỗi 302 → 401 |
| `docs/web-features/PROGRESS.md` | Tick các mục đã kiểm bằng JMeter, thêm mục "11. Kiểm thử bằng JMeter" và nhật ký ngày 2026-11-14 |
| `.gitignore` | Bỏ qua `jmeter/results/` (file kết quả sinh lại được) |

### A3. Cài đặt ngoài repo

- JMeter 5.6.3 giải nén ở `D:\tools\apache-jmeter-5.6.3`.
- DB `petclinic_test` trên Postgres local. Đây là DB riêng để test, **không đụng tới Neon**.

### A4. Lỗi gặp trong lúc làm và cách xử lý

| Hiện tượng | Nguyên nhân | Xử lý |
|---|---|---|
| TC03 nhận 302 thay vì 401 | Lỗi của backend (xem A2) | Đã sửa `SecurityConfig` |
| Nhiều dòng đỏ ở giỏ hàng, đơn hàng, đặt lịch | psql trên PowerShell đọc file seed sai bảng mã → tên tiếng Việt vỡ, JMeter tìm theo tên không thấy | Thêm `\encoding UTF8` vào đầu file seed |
| Chạy lần 2 bị đỏ | Chưa seed lại, dữ liệu lần trước còn (khung giờ đã có người đặt, tồn kho đã giảm) | Seed lại trước mỗi lần chạy. Đây là hành vi đúng |

### A5. Kết quả chính

- Nghiệp vụ: **25/25 TC đạt**.
- Đồng thời: 10 người tranh 1 chỗ → **đúng 1** đặt được; 30 người cũng vậy.
- Hiệu năng (máy local): 100 người dùng, p95 < 10 ms, 0% lỗi. Stress khoảng 1.370 request/giây, vẫn 0% lỗi.

### A6. Việc còn lại

1. Chụp ảnh JMeter cho báo cáo (đang làm).
2. Test tay những gì JMeter không kiểm được: giao diện, mail (cần cấu hình Brevo), chuông thông báo, chatbot, đăng nhập Google.
3. Commit, deploy Render và Vercel cùng lúc.
4. Chạy test tải nhẹ lên Render, điền mục 6 của TEST-REPORT.md.

---

## Phần B. JMeter cho người mới

### B1. Kiểm thử là gì, JMeter làm gì

**Kiểm thử** là tự động kiểm tra phần mềm có làm đúng như mong đợi không. Ví dụ: "khách thường gọi API xóa sản phẩm thì **phải** bị chặn (403)".

**JMeter** đóng vai một (hoặc hàng trăm) người dùng giả, gửi request HTTP thật tới backend, rồi so kết quả trả về với kỳ vọng. JMeter không đọc code, chỉ nhìn từ bên ngoài như frontend hay Postman. Kiểu này gọi là **kiểm thử hộp đen**.

JMeter làm được 3 loại test:

| Loại | Câu hỏi trả lời | File trong dự án |
|---|---|---|
| Nghiệp vụ (functional) | Chức năng có đúng không? | `pawcare-functional.jmx` |
| Đồng thời (concurrency) | Nhiều người bấm cùng lúc có sinh lỗi không? | `pawcare-concurrency.jmx` |
| Hiệu năng (load / stress) | Bao nhiêu người dùng thì server còn nhanh? | `pawcare-load.jmx` |

### B2. Các thành phần trong một kịch bản (cây bên trái của JMeter)

| Thành phần | Hiểu nôm na | Ví dụ trong dự án |
|---|---|---|
| **Test Plan** | Cả kịch bản, lưu thành file `.jmx` | `pawcare-functional.jmx` |
| **Thread Group** | Nhóm người dùng ảo: bao nhiêu người, vào dần trong bao lâu, lặp bao lâu | 100 người, vào dần trong 30 giây, chạy 2 phút |
| **HTTP Request (Sampler)** | Một request gửi đi | `POST /api/auth/login` |
| **HTTP Request Defaults** | Cấu hình chung: host, cổng | `localhost:8080` |
| **Header Manager** | Header gửi kèm | `Authorization: Bearer ${token}` |
| **JSON Extractor** | Lấy một giá trị trong response, lưu thành biến để request sau dùng | Lấy `token` sau khi đăng nhập, lấy `id` sản phẩm theo tên |
| **Assertion** | Điều kiện kiểm tra. Không đạt thì dòng đó **đỏ** | Mã HTTP phải là 403; tổng hóa đơn phải bằng 460.000 |
| **Timer** | Chờ giữa các request | Think time 1–2 giây; Synchronizing Timer giữ 10 request lại rồi bắn cùng lúc |
| **CSV Data Set** | Đọc dữ liệu từ file CSV, mỗi người dùng ảo một dòng | `users.csv` |
| **Listener** | Nơi xem kết quả | View Results Tree, Summary Report |

Biến được viết dạng `${ten_bien}`. Ví dụ request xem pet dùng `/api/pets/${petB}`.

### B3. Một test case chạy như thế nào

Ví dụ TC09 "Khách A xem pet của B → 403":

```
1. Đăng nhập A      → JSON Extractor lấy token A
2. Đăng nhập B      → lấy token B
3. B xem danh sách pet → lấy id pet của B
4. A gọi GET /api/pets/{id pet của B} kèm token A
5. Assertion: mã trả về phải là 403  → đạt: xanh, sai: đỏ
```

Ba bước đầu là **chuẩn bị** (tên bắt đầu bằng "Chuẩn bị:"), bước cuối mới là **test thật**. Nếu bước chuẩn bị đỏ thì các test phía sau thường đỏ theo. Vì vậy **xem dòng đỏ đầu tiên trước**.

### B4. Đọc kết quả

**View Results Tree** (xem từng request):
- Xanh: đạt mọi assertion. Đỏ: có assertion không đạt.
- Tab *Sampler result*: mã HTTP, thời gian.
- Tab *Request*: JMeter đã gửi gì (URL, body, header).
- Tab *Response data*: server trả về gì. **Dòng đỏ thì xem tab này trước**, thường có thông báo lỗi.
- Tab *Assertion result*: assertion nào sai, mong đợi gì, nhận được gì.

**Summary Report / report HTML** (số liệu hiệu năng):

| Chỉ số | Ý nghĩa |
|---|---|
| Samples | Số request đã gửi |
| Average | Thời gian phản hồi trung bình (ms) |
| Median | Trung vị: một nửa số request nhanh hơn mức này |
| **p90 / p95 / p99** | 90% / 95% / 99% số request nhanh hơn mức này. **p95 là chỉ số hay dùng nhất**, vì trung bình che mất những request chậm |
| Error % | Tỉ lệ request lỗi |
| Throughput | Số request server xử lý được mỗi giây |

Ví dụ: "p95 = 7 ms" nghĩa là 95% người dùng nhận phản hồi trong vòng 7 ms.

### B5. Load test và stress test

- **Load test** (tải bình thường): người dùng ảo có nghỉ 1–2 giây giữa các thao tác, giống người thật. Trả lời câu hỏi "phòng khám có vài chục khách online thì có chạy ổn không".
- **Stress test**: bỏ thời gian nghỉ, mỗi người dùng ảo gửi request liên tục. Mục đích là đẩy server tới giới hạn để xem nó chậm ở đâu, có lỗi không.

### B6. Vì sao phải seed lại DB

Kịch bản nghiệp vụ **tạo dữ liệu thật**: đặt lịch, lập hóa đơn, trừ kho. Chạy lần 2 mà không xóa thì khung giờ đã có người đặt, tồn kho đã giảm, nên test đỏ dù code đúng.

Seed đưa DB về trạng thái ban đầu, để **mỗi lần chạy cho kết quả như nhau**. Đây là nguyên tắc cơ bản của kiểm thử: kết quả phải lặp lại được.

Đây cũng là lý do phải dùng DB riêng `petclinic_test`: seed xóa sạch dữ liệu, chạy trên DB thật là mất hết.

### B7. GUI hay dòng lệnh

| | Giao diện (GUI) | Dòng lệnh (`-n`) |
|---|---|---|
| Dùng khi | Viết, sửa kịch bản; xem từng request; chụp ảnh | Đo hiệu năng, lấy số liệu cho báo cáo |
| Vì sao | Dễ nhìn | GUI tốn CPU, làm sai số liệu khi chạy tải lớn. JMeter khuyên không đo tải bằng GUI |
| Kết quả | Hiện ngay trên cửa sổ | File `.jtl` + report HTML (`-e -o`) có biểu đồ |

### B8. Lỗi hay gặp

| Hiện tượng | Thường do |
|---|---|
| Hàng loạt dòng đỏ từ giữa kịch bản | Chưa seed lại DB, hoặc một bước "Chuẩn bị" bị lỗi |
| Tiếng Việt bị vỡ (`Thuá»‘c`) | Thiếu `-q pawcare.properties` khi mở JMeter, hoặc seed sai bảng mã |
| Tất cả request lỗi `Connection refused` | Backend chưa chạy |
| Đăng nhập tài khoản `jm_*` báo sai | Backend đang trỏ vào Neon, chưa trỏ `petclinic_test` |
| Report HTML báo thư mục đã tồn tại | Xóa thư mục `results/report-...` cũ trước khi chạy lại |

### B9. Khi trình bày với giảng viên, nên nhấn mạnh

1. **Assertion kiểm tra thật, không pass cho có**: chạy lại khi không seed thì 12 request đỏ, đúng chỗ dữ liệu đã thay đổi.
2. **JMeter đã tìm ra một lỗi thật**: API thiếu token trả 302 thay vì 401, và lỗi đã được sửa.
3. **Kiểm tra đặt trùng**: 10 request đặt lịch bắn ra trong khoảng 7 ms mà chỉ 1 thành công, nhờ khóa dòng trong DB.
4. **Giới hạn của phép đo**: JMeter và backend chạy chung một laptop, DB local, dữ liệu nhỏ. Số liệu trên Render sẽ chậm hơn.
