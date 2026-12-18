# Tinh chinh tham so model QD-18 (chi cho, setup dung nhu app.py)

> Script: `ai_service/scripts/tune_dog_model.py`

## 1. Setup danh gia

- **Giong train_no_other.py:** split 132 dong 80/20, train ~105 dong (tang cuong hoan vi), do tren CHO trong tap test (~10 dong/seed).
- Du doan dung predict_disease_scores: lay trung binh moi thu tu trieu chung (giong app.py).
- Tim kiem: RandomizedSearchCV 300 to hop / 512,000 tong, 5-fold, F1 macro tren toan bo 132 dong tang cuong.


## 2. Ket qua so sanh (xac nhan 5 seed split 80/20, do TREN CHO)

| Bo tham so | Accuracy | ± std | F1 macro |
|---|---|---|---|
| Notebook (hien tai) | 0.620 | 0.075 | 0.583 |
| Tinh chinh (moi) | 0.600 | 0.063 | 0.553 |
| Delta | -0.020 | — | -0.029 |

### Chi tiet theo seed

| Seed | Acc notebook | Acc moi | F1 notebook | F1 moi |
|---|---|---|---|---|
| 42 | 0.700 | 0.700 | 0.682 | 0.682 |
| 0 | 0.600 | 0.600 | 0.600 | 0.600 |
| 1 | 0.600 | 0.600 | 0.600 | 0.618 |
| 2 | 0.500 | 0.500 | 0.433 | 0.367 |
| 3 | 0.700 | 0.600 | 0.598 | 0.500 |

## 3. Tham so tim duoc

CV F1 macro tren tap tang cuong (toan loai): **1.0000**

| Tham so | Gia tri moi | Gia tri notebook |
|---|---|---|
| `colsample_bytree` | 0.5 | 0.8 ← **DOI** |
| `gamma` | 1.0 | — ← **DOI** |
| `learning_rate` | 0.3 | 0.2 ← **DOI** |
| `max_depth` | 2 | 6 ← **DOI** |
| `min_child_weight` | 2 | — ← **DOI** |
| `n_estimators` | 50 | 100 ← **DOI** |
| `reg_alpha` | 0.1 | — ← **DOI** |
| `reg_lambda` | 1 | — ← **DOI** |
| `subsample` | 0.8 | 1.0 ← **DOI** |

### Top-5 bo tham so theo CV score

| Hang | CV F1 | max_depth | n_estimators | lr | subsample | colsample |
|---|---|---|---|---|---|---|
| 1 | 1.0000 | 2 | 50 | 0.3 | 0.8 | 0.5 |
| 2 | 1.0000 | 6 | 300 | 0.15 | 1.0 | 0.6 |
| 3 | 1.0000 | 5 | 100 | 0.05 | 0.5 | 0.6 |
| 4 | 1.0000 | 2 | 100 | 0.15 | 0.8 | 0.8 |
| 5 | 1.0000 | 4 | 300 | 0.05 | 0.8 | 0.8 |

## 4. Nhan xet

- **~10 dong cho/seed**: dao dong rat cao, hieu qua tinh chinh kho xac nhan vung chac.
- Neu delta accuracy >= 0.05 ổn định qua 5 seed: co the dua tham so moi vao app.py.
- Neu delta < 0.05 hoac dao dong qua nhieu: giu nguyen tham so notebook (don gian hon, de tai hien so trong bao cao).
