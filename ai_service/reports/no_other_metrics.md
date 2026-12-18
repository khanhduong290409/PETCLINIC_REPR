# Model QĐ-18 — bỏ "Other", chẩn đoán cho chó, có / không tăng cường dữ liệu

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_no_other.py`. Đừng sửa tay.**

**Ngày chạy:** 2026-11-03
**Thư viện:** Python 3.14.7, scikit-learn 1.9.1, xgboost 3.4.1, pandas 3.0.5, numpy 2.5.3
**Model:** XGBoost, tham số notebook cố định `{'subsample': 1.0, 'n_estimators': 100, 'max_depth': 6, 'learning_rate': 0.2, 'colsample_bytree': 0.8}`, cùng các bước xử lý của notebook (QĐ-17)
**Đánh giá:** split 80/20 stratified × 5 seed `[42, 0, 1, 2, 3]`, dự đoán đúng như `app.py`
(trung bình mọi thứ tự triệu chứng, Yes/No suy ra, species mask, cộng 2 lớp parvo). `±` là độ lệch chuẩn giữa các seed.

---

## 1. Dữ liệu sau khi bỏ "Other"

Bỏ hẳn các dòng có bệnh chiếm < 2% → **132 dòng, 12 nhãn**. Chó: **48 dòng**.

| Loài | Nhãn | Số dòng |
|---|---|---|
| Cat | Gastroenteritis | 1 |
| Cow | Bovine Respiratory Disease | 14 |
| Cow | Bovine Tuberculosis | 15 |
| Dog | Canine Distemper | 10 |
| Dog | Canine Parvovirus | 12 |
| Dog | Gastroenteritis | 8 |
| Dog | Kennel Cough | 9 |
| Dog | Parvovirus | 9 |
| Goat | Caprine Arthritis Encephalitis | 12 |
| Horse | Equine Infectious Anemia | 9 |
| Horse | Equine Influenza | 13 |
| Pig | Swine Influenza | 10 |
| Sheep | Scrapie | 10 |

Mỗi seed: **10 dòng test của chó**, 27 dòng test của các loài có bệnh trong model (mèo bị bỏ: chỉ 1 dòng, không có trong mapping).

## 2. Tăng cường dữ liệu (chỉ tập train)

- **Hoán vị triệu chứng:** mỗi dòng → một bản cho mỗi cách xếp 4 triệu chứng vào `Symptom_1..4` (tối đa 24).
  Model học one-hot theo vị trí ô, còn app lấy trung bình mọi thứ tự lúc dự đoán.
- **Nhiễu số:** các bản hoán vị (trừ bản gốc) cộng nhiễu Gauss, độ lệch chuẩn = 5% độ lệch chuẩn của cột
  (`Age`, `Weight`, `Body_Temperature`, `Heart_Rate`), không thấp hơn giá trị nhỏ nhất của tập train.

| Cấu hình | Số dòng train (seed 42) |
|---|---|
| Không tăng cường | 105 |
| Hoán vị triệu chứng | 2520 |
| Hoán vị + nhiễu số | 2520 |

## 3. Kết quả trên chó — chỉ số chính (web chỉ chẩn đoán cho chó)

| Cấu hình | seed 42 | seed 0 | seed 1 | seed 2 | seed 3 | Accuracy | F1 macro |
|---|---|---|---|---|---|---|---|
| *Đoán bệnh phổ biến nhất của loài* | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 ± 0.000 | 0.143 ± 0.000 |
| Không tăng cường | 0.800 | 0.600 | 0.500 | 0.300 | 0.600 | **0.560 ± 0.162** | 0.558 ± 0.144 |
| Hoán vị triệu chứng | 0.700 | 0.600 | 0.600 | 0.500 | 0.700 | **0.620 ± 0.075** | 0.583 ± 0.081 |
| Hoán vị + nhiễu số | 0.800 | 0.500 | 0.600 | 0.500 | 0.500 | **0.580 ± 0.117** | 0.510 ± 0.106 |

## 4. Kết quả trên mọi loài có bệnh trong model

| Cấu hình | seed 42 | seed 0 | seed 1 | seed 2 | seed 3 | Accuracy | F1 macro |
|---|---|---|---|---|---|---|---|
| *Đoán bệnh phổ biến nhất của loài* | 0.593 | 0.593 | 0.593 | 0.593 | 0.593 | 0.593 ± 0.000 | 0.453 ± 0.000 |
| Không tăng cường | 0.741 | 0.630 | 0.741 | 0.556 | 0.704 | **0.674 ± 0.072** | 0.649 ± 0.070 |
| Hoán vị triệu chứng | 0.704 | 0.667 | 0.704 | 0.556 | 0.741 | **0.674 ± 0.064** | 0.674 ± 0.056 |
| Hoán vị + nhiễu số | 0.778 | 0.556 | 0.704 | 0.593 | 0.556 | **0.637 ± 0.089** | 0.625 ± 0.075 |

*Dê, lợn, cừu mỗi loài chỉ có 1 bệnh → species mask luôn đoán đúng. Bò, ngựa có 2 bệnh. Vì vậy số ở bảng này cao hơn
nhiều so với bảng chó mà không có nghĩa model học tốt hơn.*

## 5. Gộp dự đoán trên chó của 5 seed — per-class

Mỗi seed chỉ có khoảng 10 dòng test của chó, nên gộp lại để xem từng bệnh.

**Không tăng cường** — accuracy gộp 0.560 (n=50)

| Bệnh | Precision | Recall | F1 | Số dòng test (gộp) |
|---|---|---|---|---|
| `distemper` | 0.31 | 0.40 | 0.35 | 10 |
| `gastroenteritis` | 0.86 | 0.60 | 0.71 | 10 |
| `kennel_cough` | 0.71 | 0.50 | 0.59 | 10 |
| `parvo` | 0.57 | 0.65 | 0.60 | 20 |

**Hoán vị triệu chứng** — accuracy gộp 0.620 (n=50)

| Bệnh | Precision | Recall | F1 | Số dòng test (gộp) |
|---|---|---|---|---|
| `distemper` | 0.50 | 0.30 | 0.38 | 10 |
| `gastroenteritis` | 0.75 | 0.60 | 0.67 | 10 |
| `kennel_cough` | 0.71 | 0.50 | 0.59 | 10 |
| `parvo` | 0.59 | 0.85 | 0.69 | 20 |

**Hoán vị + nhiễu số** — accuracy gộp 0.580 (n=50)

| Bệnh | Precision | Recall | F1 | Số dòng test (gộp) |
|---|---|---|---|---|
| `distemper` | 0.44 | 0.40 | 0.42 | 10 |
| `gastroenteritis` | 0.62 | 0.50 | 0.56 | 10 |
| `kennel_cough` | 0.67 | 0.40 | 0.50 | 10 |
| `parvo` | 0.59 | 0.80 | 0.68 | 20 |

## 6. Cấu hình được chọn cho `app.py`

**Hoán vị triệu chứng** (`permute`) — accuracy trung bình trên chó cao nhất
(hòa thì xét F1 macro, vẫn hòa thì chọn cấu hình đơn giản hơn).
Confusion matrix trên chó, seed 42: `no_other_confusion_dog.png`.
