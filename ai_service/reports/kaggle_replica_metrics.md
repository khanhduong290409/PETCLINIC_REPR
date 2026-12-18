# Tái hiện notebook Kaggle "Animal Disease Prediction EDA + XGBoost"

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_kaggle_replica.py`. Đừng sửa tay.**
> Phần 1–3: tái hiện notebook để đối chiếu số. **Phần 4: model QĐ-17 (12 bệnh + "Other") — đã được QĐ-18 thay thế trên web, chỉ giữ để so sánh.**

**Nguồn:** https://www.kaggle.com/code/jasonrobinson1/animal-disease-prediction-eda-xgboost (scriptVersionId 215716776)
**Ngày chạy:** 2026-11-03
**Thư viện:** Python 3.14.7, scikit-learn 1.9.1, xgboost 3.4.1, pandas 3.0.5, numpy 2.5.3
**Dữ liệu:** cùng file `cleaned_animal_disease_prediction.csv` (431 dòng)

---

## 1. Cách notebook xử lý nhãn

Mọi bệnh chiếm **dưới 2%** (dưới 9 dòng) bị đổi thành nhãn `"Other"`:

| Nhãn | Số dòng |
|---|---|
| Other | 299 |
| Bovine Tuberculosis | 15 |
| Bovine Respiratory Disease | 14 |
| Equine Influenza | 13 |
| Canine Parvovirus | 12 |
| Caprine Arthritis Encephalitis | 12 |
| Canine Distemper | 10 |
| Scrapie | 10 |
| Swine Influenza | 10 |
| Parvovirus | 9 |
| Gastroenteritis | 9 |
| Kennel Cough | 9 |
| Equine Infectious Anemia | 9 |

→ **13 lớp**, trong đó `"Other"` chiếm **299/431 = 69.4%** dữ liệu.
Notebook **không gộp tên đồng nghĩa**: `Parvovirus` và `Canine Parvovirus` là 2 lớp khác nhau.

---

## 2. Kết quả tái hiện — đúng các bước của notebook (split 80/20, `random_state=42`, 87 dòng test)

| Model | Accuracy notebook in ra | Accuracy chạy lại | Precision (macro) | Recall (macro) | F1 (macro) | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|---|
| **Luôn đoán "Other"** (không học gì) | — | **0.6897** | — | — | 0.063 | 0.000 |
| Random Forest | 0.7356 | **0.4828** | 0.318 | 0.573 | 0.376 | 0.556 (n=27) |
| XGBoost | 0.7586 | **0.7126** | 0.392 | 0.327 | 0.346 | 0.259 (n=27) |

Tham số tốt nhất RandomizedSearchCV chọn:
- **Random Forest**: `{'n_estimators': 50, 'min_samples_split': 2, 'max_depth': 10, 'class_weight': 'balanced'}`
- **XGBoost**: `{'subsample': 1.0, 'n_estimators': 200, 'max_depth': 3, 'learning_rate': 0.1, 'colsample_bytree': 1.0}`

*Khác phiên bản scikit-learn / XGBoost nên RandomizedSearchCV chọn ra tham số khác notebook → accuracy lệch. Bảng dưới loại yếu tố này.*

### 2b. Dùng đúng tham số notebook đã chọn (không tìm kiếm lại)

| Model | Accuracy notebook in ra | Accuracy chạy lại | Precision (macro) | Recall (macro) | F1 (macro) | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|---|
| **Luôn đoán "Other"** (không học gì) | — | **0.6897** | — | — | 0.063 | 0.000 |
| Random Forest | 0.7356 | **0.4943** | 0.339 | 0.636 | 0.403 | 0.630 (n=27) |
| XGBoost | 0.7586 | **0.7471** | 0.444 | 0.344 | 0.374 | 0.259 (n=27) |

Tham số:
- **Random Forest**: `{'n_estimators': 50, 'min_samples_split': 5, 'max_depth': None, 'class_weight': 'balanced'}`
- **XGBoost**: `{'subsample': 1.0, 'n_estimators': 100, 'max_depth': 6, 'learning_rate': 0.2, 'colsample_bytree': 0.8}`

*Số Random Forest phụ thuộc mạnh vào phiên bản scikit-learn (xem dòng "Thư viện" ở đầu file): bản mới lấy mẫu
bootstrap theo xác suất tỉ lệ với `class_weight`, bản cũ lấy mẫu đều rồi nhân trọng số. Notebook dùng
`class_weight="balanced"` nên RF chỉ tái hiện được bằng thư viện cũ — `requirements_kaggle_env.txt`.*

---

## 3. Đổi seed chia dữ liệu — cùng các bước, chỉ đổi `random_state` của `train_test_split`

| Model | seed 42 | seed 0 | seed 1 | seed 2 | seed 3 | Accuracy trung bình | F1 macro trung bình |
|---|---|---|---|---|---|---|---|
| Random Forest | 0.483 | 0.414 | 0.322 | 0.368 | 0.402 | 0.398 ± 0.053 | 0.321 |
| XGBoost | 0.713 | 0.586 | 0.655 | 0.586 | 0.586 | 0.625 ± 0.051 | 0.261 |

Notebook chỉ chạy một lần chia (seed 42) và chỉ in accuracy.

---

## 4. Model QĐ-17 — đo đúng cách app dự đoán (đã thay bằng QĐ-18, xem `no_other_metrics.md`)

XGBoost với đúng tham số notebook (bảng 2b), dự đoán **đúng cách `app.py` làm**: trung bình mọi thứ tự xếp
4 triệu chứng vào `Symptom_1..4`, cột Yes/No suy ra từ triệu chứng, species mask (chỉ lớp của loài + "Other"),
cộng `Parvovirus` + `Canine Parvovirus` thành `parvo`. Chỉ chấm dòng test của **6 loài hiện trên giao diện**
(mèo, thỏ bị ẩn). Model vẫn train trên tập train của cả 8 loài như notebook.

### 4a. Theo seed chia dữ liệu (split 80/20 stratified)

| Seed | Số dòng chấm | Luôn đoán "Other" | Accuracy | F1 macro | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|
| 42 | 61 | 0.557 | **0.656** | 0.312 | 0.296 (n=27) |
| 0 | 69 | 0.609 | **0.493** | 0.198 | 0.148 (n=27) |
| 1 | 70 | 0.614 | **0.514** | 0.196 | 0.111 (n=27) |
| 2 | 70 | 0.614 | **0.557** | 0.188 | 0.185 (n=27) |
| 3 | 71 | 0.620 | **0.563** | 0.259 | 0.259 (n=27) |
| **Trung bình** | | | **0.557 ± 0.056** | 0.231 ± 0.048 | 0.200 ± 0.069 |

Seed 42: precision / recall macro **0.347 / 0.315**,
F1 macro của "luôn đoán Other" 0.060.

### 4b. Per-class — seed 42

| Bệnh | Precision | Recall | F1 | Số dòng test |
|---|---|---|---|---|
| `cow_brd` | 0.33 | 0.33 | 0.33 | 3 |
| `cow_tuberculosis` | 0.00 | 0.00 | 0.00 | 3 |
| `distemper` | 0.50 | 0.50 | 0.50 | 2 |
| `gastroenteritis` | 1.00 | 0.50 | 0.67 | 2 |
| `goat_cae` | 0.00 | 0.00 | 0.00 | 2 |
| `horse_eia` | 0.00 | 0.00 | 0.00 | 2 |
| `horse_influenza` | 0.00 | 0.00 | 0.00 | 3 |
| `kennel_cough` | 0.00 | 0.00 | 0.00 | 2 |
| `other` | 0.67 | 0.94 | 0.78 | 34 |
| `parvo` | 0.67 | 1.00 | 0.80 | 4 |
| `pig_influenza` | 1.00 | 0.50 | 0.67 | 2 |
| `sheep_scrapie` | 0.00 | 0.00 | 0.00 | 2 |

Confusion matrix: `kaggle_confusion_matrix.png`.

### 4c. 20 feature SelectKBest chọn (fit trên tập train seed 42)

`Animal_Type`, `Weight`, `Eye_Discharge`, `Body_Temperature`, `Heart_Rate`, `Duration_Num`, `Weight_Category`, `Symptom_1_Coughing`, `Symptom_1_Lameness`, `Symptom_1_Lethargy`, `Symptom_1_Vomiting`, `Symptom_2_Diarrhea`, `Symptom_2_Swollen Legs`, `Symptom_2_Vomiting`, `Symptom_3_Diarrhea`, `Symptom_3_Lethargy`, `Symptom_3_Swollen Legs`, `Symptom_4_Appetite Loss`, `Duration_2 days`, `Duration_7 days`

*`app.py` fit trên toàn bộ 431 dòng nên bộ 20 feature có thể lệch vài cột so với danh sách trên.*
