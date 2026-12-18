"""Thu tung tham so XGBoost mot (cac tham so khac giu nhu notebook), do dung cach QD-18.

Cach do giong train_no_other.py / tune_dog_model.py: split 132 dong 80/20 x 5 seed, tang cuong hoan vi
CHI tap train, du doan qua predict_disease_scores (trung binh moi thu tu trieu chung), chi tinh tren cho.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/tune_one_by_one.py
Xuat: ai_service/reports/tune_one_by_one.md (SINH TU DONG)
"""

import sys
import warnings
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from kaggle_pipeline import (
    NOTEBOOK_XGB_PARAMS,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    build_symptom_order_rows,
    build_yes_no_column_by_text,
    disease_code_of,
    load_without_other,
    predict_disease_scores,
)
from load_cleaned_animal import load_mapping

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = PROJECT_ROOT / "ai_service" / "reports" / "tune_one_by_one.md"
SEEDS = [42, 0, 1, 2, 3]
RANDOM_STATE = 42

# Tham so mac dinh cua XGBoost cho cac tham so notebook khong dat
XGB_DEFAULTS = {"min_child_weight": 1, "reg_lambda": 1, "reg_alpha": 0, "gamma": 0}

VALUES_TO_TRY = {
    "max_depth": [2, 3, 4, 6, 8],
    "n_estimators": [50, 100, 200, 300],
    "learning_rate": [0.05, 0.1, 0.2, 0.3],
    "subsample": [0.6, 0.8, 1.0],
    "colsample_bytree": [0.5, 0.8, 1.0],
    "min_child_weight": [1, 2, 3, 5],
    "reg_lambda": [0, 1, 5, 10],
    "reg_alpha": [0, 0.1, 1],
    "gamma": [0, 0.5, 1, 2],
}


def prepare_seeds():
    """Phan khong phu thuoc tham so (split, tang cuong, pipeline, dong test cho) lam mot lan cho moi seed."""
    df = load_without_other()
    _, _, disease_map = load_mapping()
    yes_no_by_text = build_yes_no_column_by_text()
    all_X = df.drop(columns=[TARGET_COLUMN])

    prepared = []
    for seed in SEEDS:
        train_df, test_df = train_test_split(df, test_size=0.2, random_state=seed,
                                             stratify=df[TARGET_COLUMN])
        train_aug = augment_training_rows(train_df, seed, add_noise=False)
        X_train_raw = train_aug.drop(columns=[TARGET_COLUMN])
        label_encoder = LabelEncoder()
        y_train = label_encoder.fit_transform(train_aug[TARGET_COLUMN])
        pipeline = NotebookFeaturePipeline().fit(X_train_raw, y_train, category_source=all_X)

        dog_cases = []
        for index in test_df.index:
            row = test_df.loc[index]
            if row["Animal_Type"] != "Dog":
                continue
            symptom_texts = []
            for column in SYMPTOM_COLUMNS:
                symptom_texts.append(row[column])
            base_row = row.drop(labels=[TARGET_COLUMN]).to_dict()
            rows = build_symptom_order_rows(base_row, symptom_texts, yes_no_by_text)
            true_code = disease_code_of("Dog", row[TARGET_COLUMN], disease_map)
            dog_cases.append((rows, true_code))

        prepared.append({
            "X_train": pipeline.transform(X_train_raw),
            "y_train": y_train,
            "pipeline": pipeline,
            "class_labels": list(label_encoder.classes_),
            "dog_cases": dog_cases,
        })
    return prepared, disease_map


def evaluate(params, prepared, disease_map):
    accs = []
    f1s = []
    for item in prepared:
        model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **params)
        model.fit(item["X_train"], item["y_train"])

        true_codes = []
        pred_codes = []
        for rows, true_code in item["dog_cases"]:
            weights = [1] * len(rows)
            scores = predict_disease_scores(model, item["pipeline"], rows, weights,
                                            item["class_labels"], "Dog", disease_map)
            true_codes.append(true_code)
            pred_codes.append(max(scores, key=scores.get))

        labels = sorted(set(true_codes) | set(pred_codes))
        accs.append(accuracy_score(true_codes, pred_codes))
        f1s.append(f1_score(true_codes, pred_codes, labels=labels, average="macro", zero_division=0))
    return accs, f1s


def main():
    prepared, disease_map = prepare_seeds()
    print("Da chuan bi du lieu 5 seed")

    base_accs, base_f1s = evaluate(NOTEBOOK_XGB_PARAMS, prepared, disease_map)
    base_acc = float(np.mean(base_accs))
    base_f1 = float(np.mean(base_f1s))
    print(f"NOTEBOOK: acc={base_acc:.3f} f1={base_f1:.3f}")

    lines = [
        "# Thử từng tham số XGBoost (model QĐ-18, chỉ chó)\n",
        "> Sinh tự động bởi `ai_service/scripts/tune_one_by_one.py`. Mỗi lần chỉ đổi MỘT tham số, "
        "các tham số khác giữ như notebook.\n",
        "Cách đo giống `train_no_other.py`: split 132 dòng 80/20 × 5 seed (42, 0, 1, 2, 3), tăng cường hoán vị "
        "chỉ tập train, dự đoán trung bình mọi thứ tự triệu chứng, chỉ tính trên chó (~10 dòng test/seed).\n",
        f"Tham số notebook: `{NOTEBOOK_XGB_PARAMS}` → accuracy **{base_acc:.3f} ± {np.std(base_accs):.3f}**, "
        f"F1 macro **{base_f1:.3f}**\n",
        "Chênh lệch 1 dòng test = 0.100 accuracy, nên độ chênh < 0.1 chưa chắc có ý nghĩa.\n",
    ]

    for name, values in VALUES_TO_TRY.items():
        lines.append(f"\n## `{name}`\n")
        lines.append("| Giá trị | Accuracy | ± std | F1 macro | Δ acc | Từng seed (acc) |")
        lines.append("|---|---|---|---|---|---|")
        current = NOTEBOOK_XGB_PARAMS.get(name, XGB_DEFAULTS.get(name))
        for value in values:
            params = dict(NOTEBOOK_XGB_PARAMS)
            params[name] = value
            accs, f1s = evaluate(params, prepared, disease_map)
            acc = float(np.mean(accs))
            f1 = float(np.mean(f1s))
            marker = " (hiện tại)" if value == current else ""
            seed_text = " / ".join(f"{a:.1f}" for a in accs)
            lines.append(f"| {value}{marker} | {acc:.3f} | {np.std(accs):.3f} | {f1:.3f} | "
                         f"{acc - base_acc:+.3f} | {seed_text} |")
            print(f"{name}={value}: acc={acc:.3f} f1={f1:.3f}")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH}")


if __name__ == "__main__":
    main()
