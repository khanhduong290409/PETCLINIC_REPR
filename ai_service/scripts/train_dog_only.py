"""Train model RIENG cho cho (48 dong), do 5 seed, so voi baseline QD-18 (0.620 ± 0.075).

Ly do thu: SelectKBest fit tren 132 dong 6 loai chon feature phan biet LOAI (Lameness, Animal_Type)
chu khong phan biet BENH cho (Vomiting, Diarrhea, Fever...). Train rieng cho -> SelectKBest
se chon dung feature benh cho.

Khac voi QD-18 (tune_one_by_one.py / app.py):
  - Chi lay 48 dong Animal_Type == Dog de train
  - SelectKBest fit tren 48 dong -> chon feature benh cho
  - Augmentation: chi doi thu tu Symptom_1..4 (nhu train_no_other.py)
  - Predict: cung cach predict_disease_scores nhu app.py (trung binh xac suat theo thu tu trieu chung)
  - Do tren ~10 dong test cho / seed

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/train_dog_only.py
Xuat: ai_service/reports/dog_only_metrics.md (SINH TU DONG)
"""

import sys
import warnings
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.feature_selection import SelectKBest, f_classif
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

REPORT_PATH = PROJECT_ROOT / "ai_service" / "reports" / "dog_only_metrics.md"
SEEDS = [42, 0, 1, 2, 3]
RANDOM_STATE = 42


def prepare_dog_seed(df_dog, seed, disease_map, yes_no_by_text):
    """Chuan bi du lieu cho mot seed: split, tang cuong, pipeline, dog_cases.

    Khac QD-18: df_dog chi gom 48 dong cho, split 80/20 tren 48 dong nay,
    SelectKBest duoc fit tren 48 dong -> chon feature benh cho.
    """
    train_df, test_df = train_test_split(
        df_dog, test_size=0.2, random_state=seed, stratify=df_dog[TARGET_COLUMN]
    )

    # Tang cuong chi tren tap train (nhu train_no_other.py)
    train_aug = augment_training_rows(train_df, seed, add_noise=False)

    X_train_raw = train_aug.drop(columns=[TARGET_COLUMN])
    label_encoder = LabelEncoder()
    y_train = label_encoder.fit_transform(train_aug[TARGET_COLUMN])

    # Fit pipeline TREN CHAM CHO (category_source dung X_train_raw de phu hop)
    pipeline = NotebookFeaturePipeline().fit(X_train_raw, y_train, category_source=X_train_raw)

    # Xay dung cac ca test cho (cach dung predict_disease_scores nhu app.py)
    dog_cases = []
    for index in test_df.index:
        row = test_df.loc[index]
        symptom_texts = [row[col] for col in SYMPTOM_COLUMNS]
        base_row = row.drop(labels=[TARGET_COLUMN]).to_dict()
        rows = build_symptom_order_rows(base_row, symptom_texts, yes_no_by_text)
        true_code = disease_code_of("Dog", row[TARGET_COLUMN], disease_map)
        dog_cases.append((rows, true_code))

    return {
        "X_train": pipeline.transform(X_train_raw),
        "y_train": y_train,
        "pipeline": pipeline,
        "class_labels": list(label_encoder.classes_),
        "dog_cases": dog_cases,
        "train_df": train_aug,  # luu de kiem tra feature importance
    }


def evaluate_one(item, params, disease_map):
    """Train model va do tren cac dog_cases cua mot seed."""
    model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **params)
    model.fit(item["X_train"], item["y_train"])

    true_codes = []
    pred_codes = []
    for rows, true_code in item["dog_cases"]:
        weights = [1] * len(rows)
        scores = predict_disease_scores(
            model, item["pipeline"], rows, weights,
            item["class_labels"], "Dog", disease_map
        )
        true_codes.append(true_code)
        pred_codes.append(max(scores, key=scores.get))

    labels = sorted(set(true_codes) | set(pred_codes))
    acc = accuracy_score(true_codes, pred_codes)
    f1 = f1_score(true_codes, pred_codes, labels=labels, average="macro", zero_division=0)
    return acc, f1, true_codes, pred_codes, model


def get_top_features(model, pipeline):
    """Lay top 10 feature duoc su dung nhieu nhat theo feature_importances_."""
    try:
        # Dung selected_columns() da co san trong NotebookFeaturePipeline
        feature_names = pipeline.selected_columns()
        importances = model.feature_importances_
        top_n = min(10, len(feature_names))
        indices = np.argsort(importances)[::-1][:top_n]
        return [(feature_names[i], float(importances[i])) for i in indices]
    except Exception as e:
        print(f"Khong lay duoc feature importance: {e}")
        return []


def main():
    df_all = load_without_other()
    _, _, disease_map = load_mapping()
    yes_no_by_text = build_yes_no_column_by_text()

    # Loc chi cho (48 dong)
    df_dog = df_all[df_all["Animal_Type"] == "Dog"].reset_index(drop=True)
    print(f"Tong so dong cho: {len(df_dog)}, nhan: {df_dog[TARGET_COLUMN].nunique()}")
    print(df_dog[TARGET_COLUMN].value_counts().to_string())

    # Kiem tra nhan it hon 2 dong -> khong the split stratified
    label_counts = df_dog[TARGET_COLUMN].value_counts()
    rare_labels = label_counts[label_counts < 2].index.tolist()
    if rare_labels:
        print(f"CANH BAO: Cac nhan chi co 1 dong -> co the mat o mot so seed: {rare_labels}")

    # Chuan bi du lieu 5 seed
    prepared = []
    for seed in SEEDS:
        try:
            item = prepare_dog_seed(df_dog, seed, disease_map, yes_no_by_text)
            prepared.append((seed, item, None))
        except Exception as e:
            # Mot so seed co the fail neu nhan chi 1 dong (khong split duoc)
            prepared.append((seed, None, str(e)))
            print(f"seed {seed}: LOI {e}")

    # Danh gia tren 5 seed
    accs, f1s = [], []
    rows_report = []
    top_features_seed0 = []

    for seed, item, error in prepared:
        if error:
            rows_report.append({"seed": seed, "acc": None, "f1": None, "error": error})
            continue
        acc, f1, true_codes, pred_codes, model = evaluate_one(item, NOTEBOOK_XGB_PARAMS, disease_map)
        accs.append(acc)
        f1s.append(f1)
        rows_report.append({
            "seed": seed, "acc": acc, "f1": f1,
            "true_codes": true_codes, "pred_codes": pred_codes
        })
        print(f"seed {seed}: acc={acc:.3f} f1={f1:.3f} | true={true_codes} pred={pred_codes}")

        # Lay feature importance tu seed dau tien thanh cong
        if not top_features_seed0:
            top_features_seed0 = get_top_features(model, item["pipeline"])

    if accs:
        mean_acc = float(np.mean(accs))
        std_acc = float(np.std(accs))
        mean_f1 = float(np.mean(f1s))
        print(f"\nKET QUA: accuracy {mean_acc:.3f} ± {std_acc:.3f} | F1 macro {mean_f1:.3f}")
        print(f"Baseline QD-18 (train 132 dong): 0.620 ± 0.075 | F1 0.583")
        print(f"Chenh: acc {mean_acc - 0.620:+.3f}, F1 {mean_f1 - 0.583:+.3f}")
    else:
        print("KHONG CO SEED NAO THANH CONG")

    write_report(rows_report, accs, f1s, top_features_seed0)


def write_report(rows_report, accs, f1s, top_features):
    lines = [
        "# Train model riêng cho chó — dog_only (QĐ-18 biến thể)\n",
        "> Sinh tự động bởi `ai_service/scripts/train_dog_only.py`.\n",
        "Khác QĐ-18: chỉ dùng 48 dòng `Animal_Type == Dog` để train và split, "
        "SelectKBest được fit trên 48 dòng → chọn feature bệnh chó thay vì feature loài.\n",
        "Tham số XGBoost: giống notebook (không thay đổi).\n",
        "Baseline QĐ-18 (train 132 dòng, chỉ đo trên chó): **0.620 ± 0.075**, F1 macro **0.583**\n",
        "| Seed | Accuracy | F1 macro | Nhãn thật | Nhãn đoán | Lỗi |",
        "|---|---|---|---|---|---|",
    ]

    for r in rows_report:
        if r.get("error"):
            lines.append(f"| {r['seed']} | — | — | — | — | {r['error']} |")
        else:
            true_str = " / ".join(r["true_codes"])
            pred_str = " / ".join(r["pred_codes"])
            lines.append(
                f"| {r['seed']} | {r['acc']:.3f} | {r['f1']:.3f} | {true_str} | {pred_str} | — |"
            )

    if accs:
        mean_acc = float(np.mean(accs))
        std_acc = float(np.std(accs))
        mean_f1 = float(np.mean(f1s))
        delta_acc = mean_acc - 0.620
        delta_f1 = mean_f1 - 0.583
        lines.append(
            f"| **TB** | **{mean_acc:.3f} ± {std_acc:.3f}** | **{mean_f1:.3f}** | | | |"
        )
        lines.append(f"\n**So với baseline QĐ-18:** Δ accuracy = **{delta_acc:+.3f}**, Δ F1 = **{delta_f1:+.3f}**\n")
        if delta_acc >= 0.05:
            lines.append("✅ **Cải thiện đáng kể (≥ 0.05) — cân nhắc cập nhật app.py**\n")
        elif delta_acc > 0:
            lines.append("⚠️ Có cải thiện nhưng < 0.05 — không đủ ý nghĩa để thay đổi app.py\n")
        else:
            lines.append("❌ Không cải thiện so với baseline\n")

    if top_features:
        lines.append("\n## Top 10 feature quan trọng nhất (seed 42)\n")
        lines.append("| Feature | Importance |")
        lines.append("|---|---|")
        for name, imp in top_features:
            lines.append(f"| {name} | {imp:.4f} |")

    lines.append("\n## Nhận xét\n")
    lines.append("- Train riêng chó: SelectKBest fit trên 48 dòng chó → chọn feature phân biệt bệnh chó")
    lines.append("- Rủi ro: 48 dòng rất ít, kết quả variance cao")
    lines.append("- Nếu top feature bao gồm Vomiting/Diarrhea/Fever/Lethargy → pipeline đúng hướng")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH}")


if __name__ == "__main__":
    main()
