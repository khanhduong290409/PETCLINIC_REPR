# Tái hiện notebook Kaggle "Animal Disease Prediction EDA + XGBoost"

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_kaggle_replica.py`. Đừng sửa tay.**
> Phần 1–3: tái hiện notebook để đối chiếu số. **Phần 4: model đang chạy trong `/ai-diagnosis` (QĐ-17).**

**Nguồn:** https://www.kaggle.com/code/jasonrobinson1/animal-disease-prediction-eda-xgboost (scriptVersionId 215716776)
**Ngày chạy:** 2026-10-22
**Thư viện:** Python 3.10.11, scikit-learn 1.2.2, xgboost 2.1.1, pandas 2.2.3, numpy 1.26.4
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
| Random Forest | 0.7356 | **0.7356** | 0.503 | 0.490 | 0.472 | 0.444 (n=27) |
| XGBoost | 0.7586 | **0.7241** | 0.328 | 0.304 | 0.299 | 0.222 (n=27) |

Tham số tốt nhất RandomizedSearchCV chọn:
- **Random Forest**: `{'n_estimators': 50, 'min_samples_split': 5, 'max_depth': None, 'class_weight': 'balanced'}`
- **XGBoost**: `{'subsample': 1.0, 'n_estimators': 200, 'max_depth': 6, 'learning_rate': 0.1, 'colsample_bytree': 1.0}`

*Khác phiên bản scikit-learn / XGBoost nên RandomizedSearchCV chọn ra tham số khác notebook → accuracy lệch. Bảng dưới loại yếu tố này.*

### 2b. Dùng đúng tham số notebook đã chọn (không tìm kiếm lại)

| Model | Accuracy notebook in ra | Accuracy chạy lại | Precision (macro) | Recall (macro) | F1 (macro) | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|---|
| **Luôn đoán "Other"** (không học gì) | — | **0.6897** | — | — | 0.063 | 0.000 |
| Random Forest | 0.7356 | **0.7356** | 0.503 | 0.490 | 0.472 | 0.444 (n=27) |
| XGBoost | 0.7586 | **0.7586** | 0.444 | 0.345 | 0.374 | 0.259 (n=27) |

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
| Random Forest | 0.736 | 0.552 | 0.345 | 0.448 | 0.402 | 0.497 ± 0.137 | 0.340 |
| XGBoost | 0.724 | 0.575 | 0.644 | 0.575 | 0.575 | 0.618 ± 0.059 | 0.255 |

Notebook chỉ chạy một lần chia (seed 42) và chỉ in accuracy.

---

## 4. Model chạy trong chức năng `/ai-diagnosis` (QĐ-17)

XGBoost với đúng tham số notebook (bảng 2b), dự đoán **đúng cách `app.py` làm**: trung bình mọi thứ tự xếp
4 triệu chứng vào `Symptom_1..4`, cột Yes/No suy ra từ triệu chứng, species mask (chỉ lớp của loài + "Other"),
cộng `Parvovirus` + `Canine Parvovirus` thành `parvo`. Chỉ chấm dòng test của **6 loài hiện trên giao diện**
(mèo, thỏ bị ẩn). Model vẫn train trên tập train của cả 8 loài như notebook.

### 4a. Theo seed chia dữ liệu (split 80/20 stratified)

| Seed | Số dòng chấm | Luôn đoán "Other" | Accuracy | F1 macro | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|
| 42 | 61 | 0.557 | **0.672** | 0.333 | 0.296 (n=27) |
| 0 | 69 | 0.609 | **0.493** | 0.252 | 0.222 (n=27) |
| 1 | 70 | 0.614 | **0.514** | 0.201 | 0.111 (n=27) |
| 2 | 70 | 0.614 | **0.571** | 0.204 | 0.185 (n=27) |
| 3 | 71 | 0.620 | **0.577** | 0.212 | 0.185 (n=27) |
| **Trung bình** | | | **0.566 ± 0.062** | 0.241 ± 0.050 | 0.200 ± 0.060 |

Seed 42: precision / recall macro **0.412 / 0.317**,
F1 macro của "luôn đoán Other" 0.060.

### 4b. Per-class — seed 42

| Bệnh | Precision | Recall | F1 | Số dòng test |
|---|---|---|---|---|
| `cow_brd` | 1.00 | 0.33 | 0.50 | 3 |
| `cow_tuberculosis` | 0.00 | 0.00 | 0.00 | 3 |
| `distemper` | 0.50 | 0.50 | 0.50 | 2 |
| `gastroenteritis` | 1.00 | 0.50 | 0.67 | 2 |
| `goat_cae` | 0.00 | 0.00 | 0.00 | 2 |
| `horse_eia` | 0.00 | 0.00 | 0.00 | 2 |
| `horse_influenza` | 0.00 | 0.00 | 0.00 | 3 |
| `kennel_cough` | 0.00 | 0.00 | 0.00 | 2 |
| `other` | 0.65 | 0.97 | 0.78 | 34 |
| `parvo` | 0.80 | 1.00 | 0.89 | 4 |
| `pig_influenza` | 1.00 | 0.50 | 0.67 | 2 |
| `sheep_scrapie` | 0.00 | 0.00 | 0.00 | 2 |

Confusion matrix: `kaggle_confusion_matrix_kaggle_env.png`.

### 4c. 20 feature SelectKBest chọn (fit trên tập train seed 42)

`Animal_Type`, `Weight`, `Eye_Discharge`, `Body_Temperature`, `Heart_Rate`, `Duration_Num`, `Weight_Category`, `Symptom_1_Coughing`, `Symptom_1_Lameness`, `Symptom_1_Lethargy`, `Symptom_1_Vomiting`, `Symptom_2_Diarrhea`, `Symptom_2_Swollen Legs`, `Symptom_2_Vomiting`, `Symptom_3_Diarrhea`, `Symptom_3_Lethargy`, `Symptom_3_Swollen Legs`, `Symptom_4_Appetite Loss`, `Duration_2 days`, `Duration_7 days`

*`app.py` fit trên toàn bộ 431 dòng nên bộ 20 feature có thể lệch vài cột so với danh sách trên.*
