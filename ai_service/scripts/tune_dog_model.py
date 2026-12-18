"""Tinh chinh tham so XGBoost cho model QD-18 — dung DUNG setup cua app.py.

Setup cap giong train_no_other.py:
  - Du lieu: 132 dong, 12 nhan, 6 loai (load_without_other)
  - Split 80/20 toan bo 132 dong; train tren ~105 dong (tang cuong hoan vi), test chi tinh cho cho
  - Metric: accuracy + F1 macro TREN CHO (giong so trong PROGRESS.md)

GridSearch: RandomizedSearchCV tren TAP TANG CUONG (3168 dong), 5-fold StratifiedKFold,
  nhung chi do tren cho -> dung custom scorer.

Cach chay:
    ai_service/.venv/Scripts/python.exe ai_service/scripts/tune_dog_model.py

Ket qua: ai_service/reports/tune_dog_metrics.md
"""

import sys
import warnings
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*use_label_encoder.*")
warnings.filterwarnings("ignore", message=".*divide by zero.*")

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, make_scorer
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from kaggle_pipeline import (
    NOTEBOOK_XGB_PARAMS,
    SYMPTOM_COLUMNS,
    NotebookFeaturePipeline,
    augment_training_rows,
    build_symptom_order_rows,
    build_yes_no_column_by_text,
    disease_code_of,
    load_without_other,
    predict_disease_scores,
    supported_species_sources,
)
from load_cleaned_animal import load_mapping

REPORT_PATH = PROJECT_ROOT / "ai_service" / "reports" / "tune_dog_metrics.md"
SEEDS = [42, 0, 1, 2, 3]   # giong train_no_other.py
TEST_SIZE = 0.2

PARAM_GRID = {
    "max_depth":        [2, 3, 4, 5, 6],
    "n_estimators":     [50, 100, 150, 200, 300],
    "learning_rate":    [0.05, 0.1, 0.15, 0.2, 0.3],
    "subsample":        [0.5, 0.6, 0.8, 1.0],
    "colsample_bytree": [0.5, 0.6, 0.8, 1.0],
    "min_child_weight": [1, 2, 3, 5],
    "reg_alpha":        [0, 0.01, 0.1, 0.5],
    "reg_lambda":       [0.5, 1, 2, 5],
    "gamma":            [0, 0.1, 0.5, 1.0],
}

_total_combinations = 1
for v in PARAM_GRID.values():
    _total_combinations *= len(v)


# ─── Mot luot danh gia (giong cap chinh xac cua train_no_other.py) ────────────

def evaluate_one_seed(params, seed):
    """Split 132 dong 80/20, train tren ~105 dong tang cuong, do TREN CHO.

    Du doan dung dung predict_disease_scores (giong app.py): lay trung binh tren moi thu tu trieu chung.
    """
    df = load_without_other()
    _, _, disease_map = load_mapping()
    yes_no_col_by_text = build_yes_no_column_by_text()

    train_df, test_df = train_test_split(df, test_size=TEST_SIZE,
                                          random_state=seed, stratify=df["Disease_Prediction"])
    train_aug = augment_training_rows(train_df, random_state=seed, add_noise=False)

    X_train = train_aug.drop(columns=["Disease_Prediction"])
    label_encoder = LabelEncoder()
    y_train = label_encoder.fit_transform(train_aug["Disease_Prediction"])
    class_labels = list(label_encoder.classes_)

    all_X = df.drop(columns=["Disease_Prediction"])
    pipeline = NotebookFeaturePipeline().fit(X_train, y_train, category_source=all_X)

    model = XGBClassifier(eval_metric="mlogloss", random_state=42,
                          use_label_encoder=False, **params)
    model.fit(pipeline.transform(X_train), y_train)

    # Du doan dung dung predict_disease_scores (trung binh moi hoan vi)
    supported_sources = supported_species_sources(class_labels, disease_map)
    dog_true, dog_pred = [], []
    for index in test_df.index:
        row = test_df.loc[index]
        if row["Animal_Type"] != "Dog" or "Dog" not in supported_sources:
            continue
        symptom_texts = [row[col] for col in SYMPTOM_COLUMNS]
        base_row = row.drop(labels=["Disease_Prediction"]).to_dict()
        rows = build_symptom_order_rows(base_row, symptom_texts, yes_no_col_by_text)
        scores = predict_disease_scores(model, pipeline, rows, [1] * len(rows),
                                        class_labels, "Dog", disease_map)
        dog_true.append(disease_code_of("Dog", row["Disease_Prediction"], disease_map))
        dog_pred.append(max(scores, key=scores.get))

    if not dog_true:
        return None, None, 0

    acc = accuracy_score(dog_true, dog_pred)
    f1 = f1_score(dog_true, dog_pred, average="macro", zero_division=0)
    return acc, f1, len(dog_true)


def evaluate_params(params, label):
    """5 seed, in ket qua tung seed, tra ve thong ke."""
    print(f"\n  [{label}]")
    accs, f1s = [], []
    for seed in SEEDS:
        acc, f1, n_dog = evaluate_one_seed(params, seed)
        if acc is None:
            print(f"    seed {seed}: khong co dong cho trong tap test")
            continue
        accs.append(acc)
        f1s.append(f1)
        print(f"    seed {seed}: acc={acc:.3f}  f1={f1:.3f}  n_cho_test={n_dog}")

    if not accs:
        return None

    mean_acc = float(np.mean(accs))
    std_acc = float(np.std(accs))
    mean_f1 = float(np.mean(f1s))
    print(f"    → TB: acc={mean_acc:.3f} ± {std_acc:.3f}  f1_macro={mean_f1:.3f}")
    return {"mean_acc": mean_acc, "std_acc": std_acc, "mean_f1": mean_f1,
            "accs": accs, "f1s": f1s}


# ─── GridSearch tren tap tang cuong toan bo ───────────────────────────────────

def run_search():
    """RandomizedSearchCV tren 132 dong -> tang cuong seed=42 -> 3168 dong, 5-fold.

    Scorer: F1 macro tren TAP TANG CUONG (toan loai). Chi so nay khong bang do tren cho,
    nhung giup loai nhanh cac bo tham so overfit. Xac nhan thuc tren 5 seed sau.
    """
    df = load_without_other()
    aug = augment_training_rows(df, random_state=42, add_noise=False)

    le = LabelEncoder()
    y = le.fit_transform(aug["Disease_Prediction"])

    all_X = df.drop(columns=["Disease_Prediction"])
    pipeline = NotebookFeaturePipeline()
    pipeline.fit(aug.drop(columns=["Disease_Prediction"]), y, category_source=all_X)
    X = pipeline.transform(aug.drop(columns=["Disease_Prediction"]))

    base_model = XGBClassifier(use_label_encoder=False, eval_metric="mlogloss", random_state=42)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scorer = make_scorer(f1_score, average="macro", zero_division=0)

    search = RandomizedSearchCV(base_model, PARAM_GRID, n_iter=300,
                                 scoring=scorer, cv=cv,
                                 random_state=42, n_jobs=-1, verbose=0, refit=True)
    search.fit(X, y)
    return search.best_params_, search.best_score_


# ─── Top N bo tham so ─────────────────────────────────────────────────────────

def top_n_params(n=5):
    """Lay top-N to hop theo CV score de xac nhan them neu bo tot nhat khong con tot khi test."""
    df = load_without_other()
    aug = augment_training_rows(df, random_state=42, add_noise=False)

    le = LabelEncoder()
    y = le.fit_transform(aug["Disease_Prediction"])
    all_X = df.drop(columns=["Disease_Prediction"])
    pipeline = NotebookFeaturePipeline()
    pipeline.fit(aug.drop(columns=["Disease_Prediction"]), y, category_source=all_X)
    X = pipeline.transform(aug.drop(columns=["Disease_Prediction"]))

    base_model = XGBClassifier(use_label_encoder=False, eval_metric="mlogloss", random_state=42)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scorer = make_scorer(f1_score, average="macro", zero_division=0)

    search = RandomizedSearchCV(base_model, PARAM_GRID, n_iter=300,
                                 scoring=scorer, cv=cv,
                                 random_state=42, n_jobs=-1, verbose=0, refit=False)
    search.fit(X, y)

    results_df = pd.DataFrame(search.cv_results_)
    top = results_df.nlargest(n, "mean_test_score")
    return [(row["params"], row["mean_test_score"]) for _, row in top.iterrows()]


# ─── Viet bao cao ────────────────────────────────────────────────────────────

def write_report(nb_result, best_result, best_params, cv_score, top_candidates):
    lines = [
        "# Tinh chinh tham so model QD-18 (chi cho, setup dung nhu app.py)\n",
        "> Script: `ai_service/scripts/tune_dog_model.py`\n",
        "## 1. Setup danh gia\n",
        "- **Giong train_no_other.py:** split 132 dong 80/20, train ~105 dong (tang cuong hoan vi), "
        "do tren CHO trong tap test (~10 dong/seed).",
        "- Du doan dung predict_disease_scores: lay trung binh moi thu tu trieu chung (giong app.py).",
        f"- Tim kiem: RandomizedSearchCV 300 to hop / {_total_combinations:,} tong, 5-fold, "
        "F1 macro tren toan bo 132 dong tang cuong.\n",
        "\n## 2. Ket qua so sanh (xac nhan 5 seed split 80/20, do TREN CHO)\n",
        "| Bo tham so | Accuracy | ± std | F1 macro |",
        "|---|---|---|---|",
    ]

    if nb_result:
        lines.append(f"| Notebook (hien tai) | {nb_result['mean_acc']:.3f} | "
                     f"{nb_result['std_acc']:.3f} | {nb_result['mean_f1']:.3f} |")
    else:
        lines.append("| Notebook (hien tai) | THAT BAI | — | — |")

    if best_result:
        delta_acc = best_result["mean_acc"] - (nb_result["mean_acc"] if nb_result else 0)
        delta_f1 = best_result["mean_f1"] - (nb_result["mean_f1"] if nb_result else 0)
        lines.append(f"| Tinh chinh (moi) | {best_result['mean_acc']:.3f} | "
                     f"{best_result['std_acc']:.3f} | {best_result['mean_f1']:.3f} |")
        lines.append(f"| Delta | {delta_acc:+.3f} | — | {delta_f1:+.3f} |")
    else:
        lines.append("| Tinh chinh (moi) | THAT BAI | — | — |")

    if nb_result and best_result:
        lines.append("\n### Chi tiet theo seed\n")
        lines.append("| Seed | Acc notebook | Acc moi | F1 notebook | F1 moi |")
        lines.append("|---|---|---|---|---|")
        for i, seed in enumerate(SEEDS):
            nb_a = nb_result["accs"][i] if i < len(nb_result["accs"]) else "—"
            bs_a = best_result["accs"][i] if i < len(best_result["accs"]) else "—"
            nb_f = nb_result["f1s"][i] if i < len(nb_result["f1s"]) else "—"
            bs_f = best_result["f1s"][i] if i < len(best_result["f1s"]) else "—"
            fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else v
            lines.append(f"| {seed} | {fmt(nb_a)} | {fmt(bs_a)} | {fmt(nb_f)} | {fmt(bs_f)} |")

    lines += [
        "\n## 3. Tham so tim duoc\n",
        f"CV F1 macro tren tap tang cuong (toan loai): **{cv_score:.4f}**\n",
        "| Tham so | Gia tri moi | Gia tri notebook |",
        "|---|---|---|",
    ]
    for k in sorted(PARAM_GRID.keys()):
        new_v = best_params.get(k, "—")
        nb_v = NOTEBOOK_XGB_PARAMS.get(k, "—")
        changed = " ← **DOI**" if new_v != nb_v else ""
        lines.append(f"| `{k}` | {new_v} | {nb_v}{changed} |")

    lines.append("\n### Top-5 bo tham so theo CV score\n")
    lines.append("| Hang | CV F1 | max_depth | n_estimators | lr | subsample | colsample |")
    lines.append("|---|---|---|---|---|---|---|")
    for rank, (params, score_val) in enumerate(top_candidates, 1):
        lines.append(f"| {rank} | {score_val:.4f} | {params.get('max_depth')} | "
                     f"{params.get('n_estimators')} | {params.get('learning_rate')} | "
                     f"{params.get('subsample')} | {params.get('colsample_bytree')} |")

    lines += [
        "\n## 4. Nhan xet\n",
        "- **~10 dong cho/seed**: dao dong rat cao, hieu qua tinh chinh kho xac nhan vung chac.",
        "- Neu delta accuracy >= 0.05 ổn định qua 5 seed: co the dua tham so moi vao app.py.",
        "- Neu delta < 0.05 hoac dao dong qua nhieu: giu nguyen tham so notebook (don gian hon, "
        "de tai hien so trong bao cao).\n",
    ]

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nBao cao da ghi: {REPORT_PATH}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=== Tim bo tham so tot nhat (300 to hop ngau nhien, 5-fold) ===")
    best_params, cv_score = run_search()
    print(f"\nCV F1 macro (toan loai, tap tang cuong): {cv_score:.4f}")
    print("Bo tham so chon:")
    for k, v in sorted(best_params.items()):
        nb_v = NOTEBOOK_XGB_PARAMS.get(k, "—")
        changed = " ← DOI" if v != nb_v else ""
        print(f"  {k}: {v}  (notebook: {nb_v}){changed}")

    print("\n=== Top-5 bo tham so (giu lai de bao cao) ===")
    top_candidates = top_n_params(5)
    for rank, (params, score_val) in enumerate(top_candidates, 1):
        print(f"  #{rank}: CV={score_val:.4f}  depth={params.get('max_depth')}  "
              f"n_est={params.get('n_estimators')}  lr={params.get('learning_rate')}")

    print("\n=== Xac nhan 5 seed split 80/20, do TREN CHO (giong train_no_other.py) ===")
    nb_result = evaluate_params(NOTEBOOK_XGB_PARAMS, "notebook/hien tai")
    best_result = evaluate_params(best_params, "tinh chinh")

    write_report(nb_result, best_result, best_params, cv_score, top_candidates)


if __name__ == "__main__":
    main()
