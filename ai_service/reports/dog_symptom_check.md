# Kiểm tra bổ sung model cờ triệu chứng

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/check_dog_symptom.py`. Đừng sửa tay.**

**Ngày chạy:** 2026-11-23. Số của RULE / SIMPLE là số lạc quan (cấu hình đã chọn khi nhìn cả 48 dòng).

## 1. Quét 561 tổ hợp 1–4 triệu chứng (bỏ trống mọi ô khác, train đủ 48 dòng chó)

| Model | Ra distemper | Ra gastroenteritis | Ra kennel_cough | Ra parvo | Số bộ xác suất khác nhau | Xác suất bệnh đứng đầu (TB, lớn nhất) |
|---|---|---|---|---|---|---|
| Model web hiện tại (QĐ-18) | 0 | 0 | 0 | 561 | 4 | 0.82, 0.85 |
| RULE = O / mask / nb / cân bằng / +4 dòng | 245 | 77 | 145 | 94 | 561 | 0.42, 0.66 |
| SIMPLE = S / median / nb / cân bằng / +4 dòng | 212 | 145 | 167 | 37 | 561 | 0.51, 0.87 |

## 2. Chủ nuôi chỉ chọn 2 triệu chứng (mọi cặp của từng dòng test, 5-fold × 10)

| Model | Accuracy | F1 macro | Top-2 | Log loss | Tỉ lệ ra parvo |
|---|---|---|---|---|---|
| Model web hiện tại (QĐ-18) | 0.382 ± 0.043 | 0.186 ± 0.025 | 0.634 | 2.13 | 0.81 |
| RULE (lạc quan) | 0.419 ± 0.019 | 0.413 ± 0.011 | 0.763 | 1.24 | 0.36 |
| SIMPLE (lạc quan) | 0.376 ± 0.008 | 0.389 ± 0.006 | 0.742 | 1.27 | 0.23 |

## 3. Chênh lệch số nested đã hiệu chỉnh − mốc, khoảng 95% (bootstrap theo nhóm dòng trùng)

Log loss: âm = tốt hơn. Khoảng chứa 0 = chưa chắc khác nhau.

| So với | Kịch bản | Accuracy | F1 macro | Top-2 | Log loss |
|---|---|---|---|---|---|
| Mức nền (luôn parvo) | Đủ chỉ số (trang bác sĩ) | +0.004 [-0.171, +0.169] | +0.268 [+0.145, +0.355] | +0.171 [-0.020, +0.352] | -0.048 [-0.295, +0.241] |
| Mức nền (luôn parvo) | Trang chủ nuôi (không nhiệt độ, nhịp tim) | +0.002 [-0.168, +0.167] | +0.264 [+0.144, +0.353] | +0.175 [-0.016, +0.359] | -0.043 [-0.286, +0.245] |
| Mức nền (luôn parvo) | Chỉ triệu chứng | +0.021 [-0.158, +0.185] | +0.285 [+0.168, +0.366] | +0.225 [+0.041, +0.404] | -0.105 [-0.332, +0.156] |
| Model web hiện tại (QĐ-18) | Đủ chỉ số (trang bác sĩ) | +0.013 [-0.130, +0.153] | +0.067 [-0.059, +0.189] | +0.169 [+0.040, +0.306] | -1.067 [-1.649, -0.481] |
| Model web hiện tại (QĐ-18) | Trang chủ nuôi (không nhiệt độ, nhịp tim) | -0.027 [-0.167, +0.115] | +0.071 [-0.048, +0.186] | +0.171 [+0.041, +0.300] | -1.078 [-1.702, -0.437] |
| Model web hiện tại (QĐ-18) | Chỉ triệu chứng | +0.077 [-0.066, +0.213] | +0.252 [+0.147, +0.334] | +0.206 [+0.081, +0.327] | -0.876 [-1.332, -0.397] |
