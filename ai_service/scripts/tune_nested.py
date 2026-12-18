"""Tinh chinh DONG THOI nhieu tham so XGBoost bang nested CV (khong ro ri).

Voi moi seed ngoai (cung split 80/20 nhu train_no_other.py):
  1. VONG TRONG: chi dung tap train, chia 3 fold theo dong GOC (tang cuong chi lam tren phan train cua fold),
     thu N to hop tham so (chon ngau nhien + tham so notebook), cham bang accuracy tren cho cua cac dong
     validation goc. Chon to hop tot nhat.
  2. VONG NGOAI: train lai bang to hop do tren ca tap train, do tren tap test (chua tung dung de chon),
     dung cach du doan nhu app.py. So voi tham so notebook tren cung tap test.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/tune_nested.py
Xuat: ai_service/reports/tune_nested.md (SINH TU DONG)
"""

import random
import sys
import warnings
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")

import numpy as np
from joblib import Parallel, delayed
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from kaggle_pipeline import (
    NOTEBOOK_XGB_PARAMS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    disease_code_of,
    load_without_other,
)
from load_cleaned_animal import load_mapping
from tune_one_by_one import SEEDS, evaluate, prepare_seeds

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = PROJECT_ROOT / "ai_service" / "reports" / "tune_nested.md"
CANDIDATE_COUNT = 60
INNER_FOLDS = 3
SEARCH_SEED = 7

PARAM_GRID = {
    "max_depth": [2, 3, 4, 6, 8],
    "n_estimators": [50, 100, 200, 300],
    "learning_rate": [0.05, 0.1, 0.2, 0.3],
    "subsample": [0.6, 0.8, 1.0],
    "colsample_bytree": [0.5, 0.8, 1.0],
    "min_child_weight": [1, 2, 3, 5],
    "reg_lambda": [1, 5, 10],
    "gamma": [0, 0.5, 1],
}


def build_candidates():
    """Tham so notebook luon la ung vien dau tien, de 'khong doi gi' cung duoc xet cong bang."""
    rng = random.Random(SEARCH_SEED)
    candidates = [dict(NOTEBOOK_XGB_PARAMS)]
    while len(candidates) < CANDIDATE_COUNT:
        params = {}
        for name, values in PARAM_GRID.items():
            params[name] = rng.choice(values)
        if params not in candidates:
            candidates.append(params)
    return candidates


def prepare_inner_folds(train_df, all_X, seed):
    """Du lieu cac fold trong cua mot seed ngoai (khong phu thuoc tham so)."""
    folds = []
    splitter = StratifiedKFold(n_splits=INNER_FOLDS, shuffle=True, random_state=seed)
    labels = train_df[TARGET_COLUMN]
    for inner_train_index, inner_val_index in splitter.split(train_df, labels):
        inner_train = train_df.iloc[inner_train_index]
        inner_val = train_df.iloc[inner_val_index]

        augmented = augment_training_rows(inner_train, seed, add_noise=False)
        X_train_raw = augmented.drop(columns=[TARGET_COLUMN])
        label_encoder = LabelEncoder()
        y_train = label_encoder.fit_transform(augmented[TARGET_COLUMN])
        pipeline = NotebookFeaturePipeline().fit(X_train_raw, y_train, category_source=all_X)

        dog_val = inner_val[inner_val["Animal_Type"] == "Dog"]
        folds.append({
            "X_train": pipeline.transform(X_train_raw),
            "y_train": y_train,
            "class_labels": list(label_encoder.classes_),
            "X_val": pipeline.transform(dog_val.drop(columns=[TARGET_COLUMN])),
            "val_labels": list(dog_val[TARGET_COLUMN]),
        })
    return folds


def inner_score(params, folds, disease_map):
    """Accuracy gop tren cho cua cac fold validation (thu tu trieu chung goc, species mask Dog)."""
    correct = 0
    total = 0
    for fold in folds:
        model = XGBClassifier(eval_metric="mlogloss", random_state=42, n_jobs=1, **params)
        model.fit(fold["X_train"], fold["y_train"])
        probabilities = model.predict_proba(fold["X_val"])

        for row_index, true_label in enumerate(fold["val_labels"]):
            scores = {}
            for class_index, class_label in enumerate(fold["class_labels"]):
                code = disease_code_of("Dog", class_label, disease_map)
                if code is None:
                    continue
                scores[code] = scores.get(code, 0.0) + float(probabilities[row_index][class_index])
            predicted_code = max(scores, key=scores.get)
            true_code = disease_code_of("Dog", true_label, disease_map)
            if predicted_code == true_code:
                correct += 1
            total += 1
    return correct / total


def main():
    df = load_without_other()
    _, _, disease_map = load_mapping()
    all_X = df.drop(columns=[TARGET_COLUMN])
    candidates = build_candidates()

    outer_prepared, _ = prepare_seeds()

    rows = []
    for seed_index, seed in enumerate(SEEDS):
        train_df, _ = train_test_split(df, test_size=0.2, random_state=seed, stratify=df[TARGET_COLUMN])
        folds = prepare_inner_folds(train_df, all_X, seed)

        scores = Parallel(n_jobs=-1)(delayed(inner_score)(p, folds, disease_map) for p in candidates)
        best_index = int(np.argmax(scores))  # hoa -> ung vien dung truoc (notebook dung dau)
        best_params = candidates[best_index]

        single = [outer_prepared[seed_index]]
        chosen_acc, chosen_f1 = evaluate(best_params, single, disease_map)
        notebook_acc, notebook_f1 = evaluate(NOTEBOOK_XGB_PARAMS, single, disease_map)
        rows.append({
            "seed": seed, "best_params": best_params, "inner_best": scores[best_index],
            "inner_notebook": scores[0], "chosen_acc": chosen_acc[0], "notebook_acc": notebook_acc[0],
            "chosen_f1": chosen_f1[0], "notebook_f1": notebook_f1[0],
        })
        print(f"seed {seed}: trong tot nhat {scores[best_index]:.3f} (notebook {scores[0]:.3f}) | "
              f"ngoai chon={chosen_acc[0]:.2f} notebook={notebook_acc[0]:.2f} | {best_params}", flush=True)

    write_report(rows)


def write_report(rows):
    chosen = [r["chosen_acc"] for r in rows]
    notebook = [r["notebook_acc"] for r in rows]
    chosen_f1 = [r["chosen_f1"] for r in rows]
    notebook_f1 = [r["notebook_f1"] for r in rows]

    lines = [
        "# Tinh chinh dong thoi nhieu tham so — nested CV (model QD-18, chi cho)\n",
        "> Sinh tu dong boi `ai_service/scripts/tune_nested.py`.\n",
        f"Moi seed ngoai: vong trong chi dung tap train, {INNER_FOLDS}-fold theo dong goc, thu {CANDIDATE_COUNT} to hop "
        "(random + tham so notebook), chon theo accuracy tren cho; sau do do tren tap test chua tung dung de chon "
        "(cach du doan nhu app.py). Khong ro ri vi tang cuong chi lam tren phan train cua tung fold.\n",
        "| Seed | Acc to hop chon | Acc notebook | Chenh | F1 chon | F1 notebook | Acc vong trong (chon / notebook) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['seed']} | {r['chosen_acc']:.3f} | {r['notebook_acc']:.3f} | "
                     f"{r['chosen_acc'] - r['notebook_acc']:+.3f} | {r['chosen_f1']:.3f} | {r['notebook_f1']:.3f} | "
                     f"{r['inner_best']:.3f} / {r['inner_notebook']:.3f} |")
    lines.append(f"| **TB** | **{np.mean(chosen):.3f} ± {np.std(chosen):.3f}** | **{np.mean(notebook):.3f} ± {np.std(notebook):.3f}** | "
                 f"**{np.mean(chosen) - np.mean(notebook):+.3f}** | {np.mean(chosen_f1):.3f} | {np.mean(notebook_f1):.3f} | |")
    lines.append("\n## To hop duoc chon o tung seed\n")
    for r in rows:
        lines.append(f"- seed {r['seed']}: `{r['best_params']}`")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH}")


if __name__ == "__main__":
    main()

