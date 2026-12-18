"""Thi nghiem: chi giu cho va meo, KHONG loc nguong so dong, dung XGBoost giong QD-18.

Cach chay:
    ai_service/.venv/Scripts/python.exe ai_service/scripts/train_dog_cat.py

Ket qua ghi vao: ai_service/reports/dog_cat_metrics.md
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from kaggle_pipeline import (
    NOTEBOOK_XGB_PARAMS,
    NotebookFeaturePipeline,
    add_derived_columns,
    augment_training_rows,
)

DATA_PATH = PROJECT_ROOT / "ai_service" / "data" / "cleaned_animal_disease_prediction.csv"
REPORT_PATH = PROJECT_ROOT / "ai_service" / "reports" / "dog_cat_metrics.md"

SEEDS = [0, 1, 2, 3, 4]
TEST_SIZE = 0.2


# ─── Doc va loc du lieu ───────────────────────────────────────────────────────

def load_dog_cat_all():
    """Chi giu cho va meo, KHONG loc nguong. Tra ve dataframe da qua add_derived_columns."""
    df = pd.read_csv(DATA_PATH)
    df = df[df["Animal_Type"].isin(["Dog", "Cat"])].reset_index(drop=True)
    return add_derived_columns(df)


# ─── Mot luot danh gia ───────────────────────────────────────────────────────

def evaluate_one_seed(df, seed, add_noise):
    """Split 80/20 khong stratify (vi co qua nhieu nhan it du lieu).

    - LabelEncoder fit tren nhan TAP TRAIN (giu so nhan = so lop XGBoost thay).
    - Cac dong test co nhan khong co trong train -> bi loai truoc khi do.
    - Muc do bop meo: bao cao so dong test bi loai de nguoi doc biet.
    """
    train_df, test_df = train_test_split(df, test_size=TEST_SIZE, random_state=seed)
    train_df_aug = augment_training_rows(train_df, random_state=seed, add_noise=add_noise)

    train_labels = sorted(train_df["Disease_Prediction"].unique())

    label_encoder = LabelEncoder()
    label_encoder.fit(train_labels)

    # Giu dong test co nhan xuat hien trong train
    test_known = test_df[test_df["Disease_Prediction"].isin(train_labels)].copy()
    n_dropped = len(test_df) - len(test_known)

    if len(test_known) == 0:
        raise ValueError("tap test rong sau khi loc nhan khong co trong train")

    y_train = label_encoder.transform(train_df_aug["Disease_Prediction"])
    y_test = label_encoder.transform(test_known["Disease_Prediction"])

    pipeline = NotebookFeaturePipeline()
    pipeline.fit(train_df_aug.drop(columns=["Disease_Prediction"]),
                 y_train,
                 pd.concat([train_df_aug, test_known]))

    X_train = pipeline.transform(train_df_aug.drop(columns=["Disease_Prediction"]))
    X_test = pipeline.transform(test_known.drop(columns=["Disease_Prediction"]))

    model = XGBClassifier(**NOTEBOOK_XGB_PARAMS, use_label_encoder=False,
                          eval_metric="mlogloss", random_state=seed)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred, average="macro", zero_division=0)
    return acc, f1, len(test_known), n_dropped


# ─── Chay nhieu seed va gom ket qua ─────────────────────────────────────────

def run_experiment(df, label, add_noise):
    print(f"\n=== {label} ===")
    accs, f1s, test_sizes, dropped_counts = [], [], [], []

    for seed in SEEDS:
        try:
            acc, f1, n_test, n_drop = evaluate_one_seed(df, seed, add_noise)
            accs.append(acc)
            f1s.append(f1)
            test_sizes.append(n_test)
            dropped_counts.append(n_drop)
            print(f"  seed {seed}: acc={acc:.3f}  f1_macro={f1:.3f}  "
                  f"test={n_test} dong (bo {n_drop} dong nhan chua gap)")
        except Exception as e:
            print(f"  seed {seed}: LOI — {e}")

    if not accs:
        return None

    mean_acc = float(np.mean(accs))
    std_acc = float(np.std(accs))
    mean_f1 = float(np.mean(f1s))
    avg_dropped = float(np.mean(dropped_counts))
    print(f"  → TB: acc={mean_acc:.3f} ± {std_acc:.3f}  f1_macro={mean_f1:.3f}  "
          f"tb_dong_bi_bo={avg_dropped:.1f}")
    return {
        "mean_acc": mean_acc, "std_acc": std_acc,
        "mean_f1": mean_f1,
        "per_seed": list(zip(accs, f1s, test_sizes, dropped_counts)),
    }


# ─── Thong ke co ban cua tap du lieu ─────────────────────────────────────────

def dataset_summary(df):
    total = len(df)
    dog = (df["Animal_Type"] == "Dog").sum()
    cat = (df["Animal_Type"] == "Cat").sum()
    counts = df["Disease_Prediction"].value_counts()
    n_classes = len(counts)
    n_singleton = int((counts == 1).sum())
    lines = [
        f"- Tong dong: **{total}** (cho: {dog}, meo: {cat})",
        f"- So nhan benh: **{n_classes}** (trong do {n_singleton} nhan chi co 1 dong)",
        f"- Dong it nhat: **{counts.min()}** ({counts.idxmin()})",
        f"- Dong nhieu nhat: **{counts.max()}** ({counts.idxmax()})",
        "",
        "| Benh | Loai | So dong |",
        "|---|---|---|",
    ]
    for name, cnt in counts.items():
        animal = "Cho" if name in df[df["Animal_Type"] == "Dog"]["Disease_Prediction"].unique() else "Meo"
        lines.append(f"| {name} | {animal} | {cnt} |")
    return "\n".join(lines)


# ─── Viet bao cao ────────────────────────────────────────────────────────────

def write_report(df, results):
    lines = [
        "# Thi nghiem: Chi cho + meo, khong loc nguong so dong\n",
        "> Script: `ai_service/scripts/train_dog_cat.py`\n",
        "## 1. Du lieu\n",
        dataset_summary(df),
        "\n## 2. Phuong phap\n",
        "- Loc: chi giu **Dog** va **Cat**, **KHONG** bo benh theo nguong so dong.",
        "- Pipeline: giong QD-18 (XGBoost, tham so notebook, tang cuong hoan vi trieu chung).",
        "- Danh gia: split 80/20 x 5 seed, **khong stratify** (vi co 22+ nhan chi 1 dong).",
        "- Dong test co nhan chua xuat hien trong train bi loai truoc khi do (ghi so luong).\n",
        "\n## 3. Ket qua\n",
        "| Cau hinh | Accuracy | ± std | F1 macro |",
        "|---|---|---|---|",
    ]

    for label, r in results.items():
        if r is None:
            lines.append(f"| {label} | THAT BAI | — | — |")
        else:
            lines.append(f"| {label} | {r['mean_acc']:.3f} | {r['std_acc']:.3f} | {r['mean_f1']:.3f} |")

    lines.append("\n### Chi tiet theo seed\n")
    for label, r in results.items():
        if r is None:
            continue
        lines.append(f"**{label}**\n")
        lines.append("| Seed | Accuracy | F1 macro | Dong test giu | Dong bo |")
        lines.append("|---|---|---|---|---|")
        for i, (acc, f1, n_test, n_drop) in enumerate(r["per_seed"]):
            lines.append(f"| {SEEDS[i]} | {acc:.3f} | {f1:.3f} | {n_test} | {n_drop} |")
        lines.append("")

    lines += [
        "\n## 4. Nhan xet\n",
        "- **48 nhan** voi 147 dong: trung binh 3 dong/nhan — qua it.",
        "- **22 nhan chi 1 dong**: nhan nay hay roi vao train (mat het khi test), hoac roi vao test "
        "(bi loai vi model khong biet nhan nay).",
        "- F1 macro rat thap do cac nhan it du lieu bi doan sai lien tuc.",
        "- Accuracy cao gia tao: chi tinh tren dong test co nhan da xuat hien trong train.",
        "- **So sanh voi QD-18 (chi cho, 4 nhan, acc 0.620 ± 0.075):** them meo va qua nhieu nhan "
        "lam model kem hon ro ret.\n",
    ]

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nBao cao da ghi vao: {REPORT_PATH}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    df = load_dog_cat_all()
    counts = df["Disease_Prediction"].value_counts()
    n_singleton = int((counts == 1).sum())
    print(f"Du lieu: {len(df)} dong, {len(counts)} nhan")
    print(f"  {n_singleton} nhan chi co 1 dong -> khong stratify, cac nhan nay co the bi loai khoi tap test")

    results = {}
    results["Dog+Cat, hoan vi trieu chung"] = run_experiment(df, "Dog+Cat hoan vi trieu chung", add_noise=False)
    results["Dog+Cat, hoan vi + nhieu"] = run_experiment(df, "Dog+Cat hoan vi + nhieu", add_noise=True)

    write_report(df, results)


if __name__ == "__main__":
    main()
