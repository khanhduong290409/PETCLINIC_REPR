# Bỏ cột chữ `Duration` khỏi model web QĐ-18 — thí nghiệm

> File này sinh tự động bởi `ai_service/scripts/compare_duration_text.py`. Đừng sửa tay.

**Ngày chạy:** 2026-12-17 · **Cách chia:** 5-fold gom nhóm dòng trùng × 10 lần trên dòng chó, giống `scenario_eval.py`

- **Hiện tại:** giống notebook — có cả `Duration_Num` lẫn one-hot chữ gốc (`Duration_5 days`...)
- **Bỏ cột chữ:** chỉ giữ `Duration_Num` (`"2 weeks"` → 14)

**Tiêu chí chấp nhận (đặt trước khi chạy), kịch bản chủ nuôi:** accuracy và F1 macro không thấp hơn, log loss không cao hơn model hiện tại.

## Đủ chỉ số (trang bác sĩ)

| Chỉ số | Hiện tại | Bỏ cột chữ |
|---|---|---|
| Accuracy | 0.429 ± 0.043 | 0.440 ± 0.040 |
| F1 macro | 0.353 ± 0.040 | 0.365 ± 0.043 |
| Top-2 | 0.648 ± 0.030 | 0.667 ± 0.051 |
| Log loss | 2.329 ± 0.152 | 2.277 ± 0.159 |
| Tỉ lệ đoán parvo | 0.540 ± 0.065 | 0.546 ± 0.051 |

Chênh accuracy (bỏ − hiện tại) theo từng lần chia: trung bình +0.010, tốt hơn 5/10 lần, kém hơn 2/10 lần.

## Trang chủ nuôi (không nhiệt độ, nhịp tim)

| Chỉ số | Hiện tại | Bỏ cột chữ |
|---|---|---|
| Accuracy | 0.467 ± 0.050 | 0.477 ± 0.044 |
| F1 macro | 0.345 ± 0.055 | 0.347 ± 0.048 |
| Top-2 | 0.650 ± 0.047 | 0.669 ± 0.025 |
| Log loss | 2.345 ± 0.202 | 2.331 ± 0.176 |
| Tỉ lệ đoán parvo | 0.681 ± 0.050 | 0.702 ± 0.054 |

Chênh accuracy (bỏ − hiện tại) theo từng lần chia: trung bình +0.010, tốt hơn 5/10 lần, kém hơn 2/10 lần.

## Chỉ triệu chứng

| Chỉ số | Hiện tại | Bỏ cột chữ |
|---|---|---|
| Accuracy | 0.381 ± 0.045 | 0.396 ± 0.041 |
| F1 macro | 0.185 ± 0.024 | 0.187 ± 0.033 |
| Top-2 | 0.665 ± 0.038 | 0.683 ± 0.037 |
| Log loss | 2.080 ± 0.147 | 2.095 ± 0.124 |
| Tỉ lệ đoán parvo | 0.840 ± 0.104 | 0.856 ± 0.111 |

Chênh accuracy (bỏ − hiện tại) theo từng lần chia: trung bình +0.015, tốt hơn 3/10 lần, kém hơn 0/10 lần.

## Kết luận theo tiêu chí

- Accuracy không thấp hơn: **Đạt**
- F1 macro không thấp hơn: **Đạt**
- Log loss không cao hơn: **Đạt**

→ **Đạt cả 3 tiêu chí.** Có thể cân nhắc dùng cho web (người dùng quyết định).

## 20 feature được chọn khi train trên toàn bộ dữ liệu

| | Feature |
|---|---|
| Hiện tại | Animal_Type, Breed, Age, Weight, Appetite_Loss, Coughing, Labored_Breathing, Eye_Discharge, Body_Temperature, Heart_Rate, Duration_Num, Age_Group, Weight_Category, Symptom_1_Lameness, Symptom_2_Lameness, Symptom_3_Lameness, Symptom_4_Lameness, Duration_2 days, Duration_3 days, Duration_7 days |
| Bỏ cột chữ | Animal_Type, Breed, Age, Weight, Appetite_Loss, Coughing, Labored_Breathing, Nasal_Discharge, Eye_Discharge, Body_Temperature, Heart_Rate, Duration_Num, Age_Group, Weight_Category, Symptom_1_Lameness, Symptom_2_Lameness, Symptom_3_Diarrhea, Symptom_3_Lameness, Symptom_4_Diarrhea, Symptom_4_Lameness |

Thêm vào: Nasal_Discharge, Symptom_3_Diarrhea, Symptom_4_Diarrhea · Bị thay ra: Duration_2 days, Duration_3 days, Duration_7 days

*Thời gian chạy: 250 giây.*
