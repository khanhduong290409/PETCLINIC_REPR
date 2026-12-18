# Vì sao model web (QĐ-18) luôn ra Parvo — số đo

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/diagnose_parvo_bias.py`. Đừng sửa tay.**

**Ngày chạy:** 2026-11-23 · Model: đúng cấu hình `app.py`, dự đoán qua code của `app.py`.

## 1. Tái hiện

Chỉ nhập triệu chứng (giá trị tự điền: `{'age': 5.0, 'weight': 22.5, 'temperature': 39.2, 'heart_rate': 123.0, 'duration_days': 1.0}`), model train trên cả 132 dòng:

| Số triệu chứng | Số tổ hợp | Ra parvo | Số bộ xác suất khác nhau | Xác suất top-1 |
|---|---|---|---|---|
| 1 | 11 | 11 | **3** | 0.772–0.853 |
| 2 | 55 | 55 | **4** | 0.772–0.853 |
| 3 | 165 | 165 | **4** | 0.772–0.853 |
| 4 | 330 | 330 | **4** | 0.772–0.853 |

48 dòng chó **đã train** (không phải điểm tổng quát):

| Kịch bản | Đúng | Ra parvo |
|---|---|---|
| Đủ chỉ số (trang bác sĩ) | 0.917 | 22/48 |
| Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.729 | 33/48 |
| Chỉ triệu chứng | 0.438 | 48/48 |

## 2. Model nhìn thấy gì

20 feature SelectKBest chọn (fit trên 132 dòng × 24 hoán vị, mọi loài, 12 nhãn):

| Feature | Importance |
|---|---|
| `Appetite_Loss` | 0.344 |
| `Animal_Type` | 0.175 |
| `Duration_7 days` | 0.051 |
| `Symptom_4_Lameness` | 0.044 |
| `Symptom_3_Lameness` | 0.043 |
| `Symptom_1_Lameness` | 0.042 |
| `Coughing` | 0.038 |
| `Weight` | 0.032 |
| `Eye_Discharge` | 0.030 |
| `Breed` | 0.029 |
| `Heart_Rate` | 0.028 |
| `Duration_Num` | 0.024 |
| `Duration_3 days` | 0.022 |
| `Age` | 0.021 |
| `Duration_2 days` | 0.018 |
| `Body_Temperature` | 0.017 |
| `Weight_Category` | 0.016 |
| `Labored_Breathing` | 0.013 |
| `Age_Group` | 0.012 |
| `Symptom_2_Lameness` | 0.000 |

| Triệu chứng chọn được trên web | Feature đổi theo triệu chứng đó |
|---|---|
| `anorexia` | `Appetite_Loss` |
| `coughing` | `Coughing` |
| `dehydration` | **không có** — chọn vào không đổi kết quả |
| `diarrhea` | **không có** — chọn vào không đổi kết quả |
| `dyspnea` | `Labored_Breathing` |
| `fever` | **không có** — chọn vào không đổi kết quả |
| `lethargy` | **không có** — chọn vào không đổi kết quả |
| `nasal_discharge` | **không có** — chọn vào không đổi kết quả |
| `skin_lesion` | **không có** — chọn vào không đổi kết quả |
| `vomiting` | **không có** — chọn vào không đổi kết quả |
| `weight_loss` | **không có** — chọn vào không đổi kết quả |

## 3. Lệch giữa dữ liệu train và lúc dùng

**Cột Yes/No trên 48 dòng chó** (train dùng cột trong CSV, lúc dự đoán app suy từ triệu chứng đã chọn):

| Cột | Cột chữ có ghi → CSV = Yes | Cột chữ không ghi → CSV = Yes |
|---|---|---|
| `Appetite_Loss` | 43/43 | 5/5 |
| `Coughing` | 15/18 | 14/30 |
| `Diarrhea` | 10/16 | 9/32 |
| `Eye_Discharge` | 0/0 | 13/48 |
| `Labored_Breathing` | 5/5 | 17/43 |
| `Lameness` | 0/0 | 23/48 |
| `Nasal_Discharge` | 4/4 | 16/44 |
| `Skin_Lesions` | 1/1 | 18/47 |
| `Vomiting` | 23/34 | 5/14 |

**Số ngày bệnh trong 48 dòng chó:** 2 ngày: 5, 3 ngày: 12, 4 ngày: 14, 5 ngày: 11, 6 ngày: 4, 7 ngày: 2.

Đổi số ngày tự điền (231 tổ hợp 1–3 triệu chứng):

| Số ngày | distemper | gastroenteritis | kennel_cough | parvo |
|---|---|---|---|---|
| 1 | 0 | 0 | 0 | 231 |
| 2 | 0 | 0 | 0 | 231 |
| 3 | 0 | 0 | 0 | 231 |
| 4 | 0 | 0 | 0 | 231 |
| 5 | 0 | 0 | 0 | 231 |
| 6 | 0 | 0 | 0 | 231 |
| 7 | 0 | 0 | 0 | 231 |

Giữ triệu chứng của 48 dòng, thay 5 ô số bằng trung vị của từng bệnh:

| Dùng trung vị của | Giá trị (tuổi, cân, nhiệt, tim, ngày) | distemper | gastroenteritis | kennel_cough | parvo |
|---|---|---|---|---|---|
| distemper | [5.0, 24.0, 39.3, 120.5, 5.0] | 48 | 0 | 0 | 0 |
| gastroenteritis | [5.0, 10.0, 39.2, 130.0, 3.0] | 0 | 48 | 0 | 0 |
| kennel_cough | [5.0, 18.0, 39.3, 120.0, 5.0] | 0 | 0 | 48 | 0 |
| parvo | [4.0, 25.0, 39.2, 120.0, 4.0] | 0 | 0 | 0 | 48 |

**Dòng trùng hệt:** số dòng test chó có bản sao trong tập train ở cách chia của `train_no_other.py`: seed 42: 2, seed 0: 1, seed 1: 1, seed 2: 1, seed 3: 1.

## 4. Ablation trên dòng chưa train (5-fold gom nhóm dòng trùng × 10 lần)

### 4.1 Bỏ từng ô nhập (model web hiện tại, kịch bản đủ chỉ số)

| Biến thể | Accuracy | F1 macro | Tỉ lệ ra parvo |
|---|---|---|---|
| Đủ ô | 0.429 ± 0.043 | 0.353 ± 0.040 | 0.54 |
| Bỏ tuổi | 0.438 ± 0.056 | 0.365 ± 0.046 | 0.52 |
| Bỏ cân nặng | 0.410 ± 0.042 | 0.333 ± 0.041 | 0.47 |
| Bỏ nhiệt độ | 0.402 ± 0.043 | 0.311 ± 0.045 | 0.61 |
| Bỏ nhịp tim | 0.463 ± 0.044 | 0.348 ± 0.058 | 0.61 |
| Bỏ số ngày | 0.431 ± 0.045 | 0.340 ± 0.056 | 0.58 |
| Bỏ giống | 0.417 ± 0.052 | 0.336 ± 0.064 | 0.61 |
| Bỏ giới tính | 0.429 ± 0.043 | 0.353 ± 0.040 | 0.54 |
| Bỏ cả 5 ô số | 0.423 ± 0.032 | 0.234 ± 0.048 | 0.78 |
| Giữ ô số, thay triệu chứng bằng 1 triệu chứng cố định (sốt) | 0.402 ± 0.031 | 0.318 ± 0.037 | 0.55 |

### 4.2 Đổi cách train, cả ba kịch bản

| Model | Kịch bản | Accuracy | Precision macro | Recall macro | F1 macro | Top-2 | Log loss | Tỉ lệ ra parvo |
|---|---|---|---|---|---|---|---|---|
| Mức nền (luôn parvo) | Đủ chỉ số (trang bác sĩ) | 0.438 ± 0.000 | 0.109 ± 0.000 | 0.250 ± 0.000 | 0.152 ± 0.000 | 0.646 | 1.31 | 1.00 |
| Mức nền (luôn parvo) | Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.438 ± 0.000 | 0.109 ± 0.000 | 0.250 ± 0.000 | 0.152 ± 0.000 | 0.646 | 1.31 | 1.00 |
| Mức nền (luôn parvo) | Chỉ triệu chứng | 0.438 ± 0.000 | 0.109 ± 0.000 | 0.250 ± 0.000 | 0.152 ± 0.000 | 0.646 | 1.31 | 1.00 |
| Model web hiện tại | Đủ chỉ số (trang bác sĩ) | 0.429 ± 0.043 | 0.371 ± 0.054 | 0.352 ± 0.037 | 0.353 ± 0.040 | 0.648 | 2.33 | 0.54 |
| Model web hiện tại | Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.467 ± 0.050 | 0.410 ± 0.087 | 0.359 ± 0.054 | 0.345 ± 0.055 | 0.650 | 2.34 | 0.68 |
| Model web hiện tại | Chỉ triệu chứng | 0.381 ± 0.045 | 0.156 ± 0.032 | 0.248 ± 0.020 | 0.185 ± 0.024 | 0.665 | 2.08 | 0.84 |
| Số ngày mặc định = trung vị của chó | Đủ chỉ số (trang bác sĩ) | 0.429 ± 0.043 | 0.371 ± 0.054 | 0.352 ± 0.037 | 0.353 ± 0.040 | 0.648 | 2.33 | 0.54 |
| Số ngày mặc định = trung vị của chó | Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.467 ± 0.050 | 0.410 ± 0.087 | 0.359 ± 0.054 | 0.345 ± 0.055 | 0.650 | 2.34 | 0.68 |
| Số ngày mặc định = trung vị của chó | Chỉ triệu chứng | 0.396 ± 0.037 | 0.165 ± 0.075 | 0.243 ± 0.025 | 0.176 ± 0.027 | 0.629 | 2.25 | 0.86 |
| SelectKBest chỉ fit trên chó | Đủ chỉ số (trang bác sĩ) | 0.325 ± 0.033 | 0.248 ± 0.046 | 0.256 ± 0.033 | 0.244 ± 0.035 | 0.606 | 2.64 | 0.54 |
| SelectKBest chỉ fit trên chó | Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.410 ± 0.048 | 0.307 ± 0.076 | 0.311 ± 0.051 | 0.287 ± 0.055 | 0.625 | 2.49 | 0.65 |
| SelectKBest chỉ fit trên chó | Chỉ triệu chứng | 0.394 ± 0.047 | 0.233 ± 0.117 | 0.250 ± 0.031 | 0.193 ± 0.042 | 0.650 | 2.05 | 0.85 |
| Chỉ train trên chó | Đủ chỉ số (trang bác sĩ) | 0.354 ± 0.056 | 0.273 ± 0.073 | 0.281 ± 0.058 | 0.270 ± 0.065 | 0.646 | 2.45 | 0.54 |
| Chỉ train trên chó | Trang chủ nuôi (không nhiệt độ, nhịp tim) | 0.402 ± 0.048 | 0.270 ± 0.084 | 0.296 ± 0.060 | 0.265 ± 0.067 | 0.669 | 2.31 | 0.68 |
| Chỉ train trên chó | Chỉ triệu chứng | 0.377 ± 0.033 | 0.259 ± 0.111 | 0.269 ± 0.028 | 0.220 ± 0.037 | 0.642 | 2.07 | 0.71 |

Per-class của model web hiện tại (trung bình 10 lần chia):

| Kịch bản | Bệnh | Precision | Recall | F1 |
|---|---|---|---|---|
| Đủ chỉ số (trang bác sĩ) | `distemper` | 0.15 | 0.14 | 0.14 |
| Đủ chỉ số (trang bác sĩ) | `gastroenteritis` | 0.39 | 0.28 | 0.32 |
| Đủ chỉ số (trang bác sĩ) | `kennel_cough` | 0.39 | 0.32 | 0.35 |
| Đủ chỉ số (trang bác sĩ) | `parvo` | 0.55 | 0.67 | 0.60 |
| Trang chủ nuôi (không nhiệt độ, nhịp tim) | `distemper` | 0.02 | 0.01 | 0.01 |
| Trang chủ nuôi (không nhiệt độ, nhịp tim) | `gastroenteritis` | 0.76 | 0.29 | 0.41 |
| Trang chủ nuôi (không nhiệt độ, nhịp tim) | `kennel_cough` | 0.34 | 0.32 | 0.32 |
| Trang chủ nuôi (không nhiệt độ, nhịp tim) | `parvo` | 0.52 | 0.81 | 0.64 |
| Chỉ triệu chứng | `distemper` | 0.00 | 0.00 | 0.00 |
| Chỉ triệu chứng | `gastroenteritis` | 0.19 | 0.17 | 0.18 |
| Chỉ triệu chứng | `kennel_cough` | 0.02 | 0.02 | 0.02 |
| Chỉ triệu chứng | `parvo` | 0.41 | 0.80 | 0.54 |

## 5. Trần của riêng bộ triệu chứng

48 dòng có **15** bộ triệu chứng khác nhau; 33 dòng nằm trong bộ trùng với bệnh khác. Biết trước đáp án và luôn đoán bệnh nhiều nhất của bộ đó cũng chỉ đúng **0.708** (chặn trên lạc quan: bộ chỉ có 1 dòng được tính là đúng).

| Bộ triệu chứng (≥ 2 dòng) | distemper | gastroenteritis | kennel_cough | parvo |
|---|---|---|---|---|
| anorexia, fever, lethargy, vomiting | 4 | 0 | 0 | 9 |
| anorexia, diarrhea, lethargy, vomiting | 0 | 5 | 0 | 4 |
| anorexia, coughing, fever, lethargy | 2 | 0 | 4 | 2 |
| anorexia, coughing, lethargy, vomiting | 1 | 0 | 1 | 1 |
| anorexia, coughing, dyspnea, nasal_discharge | 2 | 0 | 0 | 0 |
| diarrhea, fever, lethargy, vomiting | 0 | 0 | 0 | 2 |
| anorexia, diarrhea, fever, vomiting | 0 | 2 | 0 | 0 |
| anorexia, coughing, dyspnea, lethargy | 0 | 0 | 2 | 0 |
