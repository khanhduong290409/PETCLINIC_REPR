# Tinh chinh dong thoi nhieu tham so — nested CV (model QD-18, chi cho)

> Sinh tu dong boi `ai_service/scripts/tune_nested.py`.

Moi seed ngoai: vong trong chi dung tap train, 3-fold theo dong goc, thu 60 to hop (random + tham so notebook), chon theo accuracy tren cho; sau do do tren tap test chua tung dung de chon (cach du doan nhu app.py). Khong ro ri vi tang cuong chi lam tren phan train cua tung fold.

| Seed | Acc to hop chon | Acc notebook | Chenh | F1 chon | F1 notebook | Acc vong trong (chon / notebook) |
|---|---|---|---|---|---|---|
| 42 | 0.700 | 0.700 | +0.000 | 0.682 | 0.682 | 0.395 / 0.316 |
| 0 | 0.600 | 0.600 | +0.000 | 0.600 | 0.600 | 0.526 / 0.474 |
| 1 | 0.600 | 0.600 | +0.000 | 0.600 | 0.600 | 0.368 / 0.263 |
| 2 | 0.500 | 0.500 | +0.000 | 0.367 | 0.433 | 0.421 / 0.316 |
| 3 | 0.700 | 0.700 | +0.000 | 0.598 | 0.598 | 0.500 / 0.447 |
| **TB** | **0.620 ± 0.075** | **0.620 ± 0.075** | **+0.000** | 0.569 | 0.583 | |

## To hop duoc chon o tung seed

- seed 42: `{'max_depth': 8, 'n_estimators': 100, 'learning_rate': 0.2, 'subsample': 0.8, 'colsample_bytree': 1.0, 'min_child_weight': 5, 'reg_lambda': 1, 'gamma': 0}`
- seed 0: `{'max_depth': 8, 'n_estimators': 50, 'learning_rate': 0.3, 'subsample': 0.6, 'colsample_bytree': 0.5, 'min_child_weight': 1, 'reg_lambda': 10, 'gamma': 0}`
- seed 1: `{'max_depth': 4, 'n_estimators': 200, 'learning_rate': 0.1, 'subsample': 1.0, 'colsample_bytree': 1.0, 'min_child_weight': 1, 'reg_lambda': 5, 'gamma': 1}`
- seed 2: `{'max_depth': 3, 'n_estimators': 200, 'learning_rate': 0.1, 'subsample': 1.0, 'colsample_bytree': 1.0, 'min_child_weight': 3, 'reg_lambda': 10, 'gamma': 0}`
- seed 3: `{'max_depth': 6, 'n_estimators': 200, 'learning_rate': 0.05, 'subsample': 0.6, 'colsample_bytree': 0.8, 'min_child_weight': 5, 'reg_lambda': 5, 'gamma': 0}`
