"""Tai hien notebook Kaggle "Animal Disease Prediction EDA + XGBoost" (jasonrobinson1).

Nguon: https://www.kaggle.com/code/jasonrobinson1/animal-disease-prediction-eda-xgboost
       (phien ban scriptVersionId=215716776, tai ngay 2026-10-22)

Phan 1-3: tai hien notebook de doi chieu so. Phan 4: do model QD-17 (12 benh + "Other") dung cach
app du doan - model nay da duoc QD-18 thay the tren web (xem train_no_other.py), chi giu de so sanh.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/train_kaggle_replica.py
Xuat: ai_service/reports/kaggle_replica_metrics.md (SINH TU DONG)
      ai_service/reports/kaggle_confusion_matrix.png (phan 4)

Chay o moi truong thu vien giong Kaggle (xem requirements_kaggle_env.txt) them --suffix kaggle_env
-> ghi ra kaggle_replica_metrics_kaggle_env.md, khong de bao cao chinh.

Phan 1 lam DUNG cac buoc cua notebook (cell 16-27), giu ca nhung cho ma project nay
khong lam (gom benh hiem thanh "Other", tinh chinh tham so, mot lan chia 80/20).
Phan 2 do them nhung gi notebook khong in ra: muc doan bua, F1 macro, accuracy khi bo
"Other", va do dao dong khi doi seed chia du lieu.
"""

import argparse
import platform
import sys
from datetime import date
from pathlib import Path

import matplotlib

# Chi luu file anh, khong mo cua so
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
import xgboost  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    ConfusionMatrixDisplay,
    accuracy_score,
    f1_score,
    make_scorer,
    precision_recall_fscore_support,
)
from sklearn.model_selection import RandomizedSearchCV, train_test_split  # noqa: E402
from sklearn.preprocessing import LabelEncoder  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from kaggle_pipeline import (  # noqa: E402
    NOTEBOOK_XGB_PARAMS,
    OTHER_CODE,
    OTHER_LABEL,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    build_symptom_order_rows,
    build_yes_no_column_by_text,
    disease_code_of,
    load_and_prepare,
    predict_disease_scores,
    supported_species_sources,
)
from load_cleaned_animal import load_mapping  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "ai_service" / "reports"

NOTEBOOK_SPLIT_SEED = 42       # notebook: train_test_split(random_state=42)
EXTRA_SPLIT_SEEDS = [0, 1, 2, 3]

# So notebook in ra (cell 27) - de doi chieu ket qua tai hien
NOTEBOOK_REPORTED = {"Random Forest": 0.7356, "XGBoost": 0.7586}

# Tham so RandomizedSearchCV cua notebook da chon (output cell 26). Khac phien ban
# scikit-learn / XGBoost thi lan tim kiem chon ra tham so khac, nen chay them mot lan
# voi dung bo tham so nay de loai yeu to do.
NOTEBOOK_BEST_PARAMS = {
    "Random Forest": {"n_estimators": 50, "min_samples_split": 5, "max_depth": None, "class_weight": "balanced"},
    "XGBoost": NOTEBOOK_XGB_PARAMS,
}


# ─── Cac buoc cua notebook ───────────────────────────────────────────────────
# Doc du lieu (cell 16-18) va dung feature (cell 21-25) nam o kaggle_pipeline.py, dung chung voi app.py

def build_features(df, split_seed):
    """Cell 19-25: chia 80/20 stratified roi dung feature tren tap train."""
    X = df.drop(columns=[TARGET_COLUMN])
    y = df[TARGET_COLUMN]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=split_seed, stratify=y
    )

    label_encoder = LabelEncoder()
    y_train_encoded = label_encoder.fit_transform(y_train)
    y_test_encoded = label_encoder.transform(y_test)

    # Notebook fit LabelEncoder tren gia tri cua CA train lan test - giu nguyen de tai hien dung
    pipeline = NotebookFeaturePipeline().fit(X_train, y_train_encoded, category_source=X)
    X_train_selected = pipeline.transform(X_train)
    X_test_selected = pipeline.transform(X_test)

    return X_train_selected, X_test_selected, y_train_encoded, y_test_encoded, label_encoder


def train_models(X_train, y_train):
    """Cell 26: RandomizedSearchCV 8 to hop tham so, 3-fold, toi uu F1 macro."""
    f1_macro_scorer = make_scorer(f1_score, average="macro")

    rf_search = RandomizedSearchCV(
        estimator=RandomForestClassifier(random_state=42),
        param_distributions={
            "n_estimators": [50, 100, 200],
            "max_depth": [5, 10, None],
            "min_samples_split": [2, 5, 10],
            "class_weight": ["balanced"],
        },
        n_iter=8, scoring=f1_macro_scorer, cv=3, n_jobs=-1, random_state=42,
    )
    # Notebook co truyen use_label_encoder=False - tham so nay da bi bo tu XGBoost 1.6, khong co tac dung
    xgb_search = RandomizedSearchCV(
        estimator=XGBClassifier(eval_metric="mlogloss", random_state=42),
        param_distributions={
            "learning_rate": [0.01, 0.1, 0.2],
            "max_depth": [3, 6, 10],
            "n_estimators": [50, 100, 200],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
        },
        n_iter=8, scoring=f1_macro_scorer, cv=3, n_jobs=-1, random_state=42,
    )

    rf_search.fit(X_train, y_train)
    xgb_search.fit(X_train, y_train)
    return {
        "Random Forest": (rf_search.best_estimator_, rf_search.best_params_),
        "XGBoost": (xgb_search.best_estimator_, xgb_search.best_params_),
    }


def train_with_notebook_params(X_train, y_train):
    rf_model = RandomForestClassifier(random_state=42, **NOTEBOOK_BEST_PARAMS["Random Forest"])
    xgb_model = XGBClassifier(eval_metric="mlogloss", random_state=42, **NOTEBOOK_BEST_PARAMS["XGBoost"])
    rf_model.fit(X_train, y_train)
    xgb_model.fit(X_train, y_train)
    return {
        "Random Forest": (rf_model, NOTEBOOK_BEST_PARAMS["Random Forest"]),
        "XGBoost": (xgb_model, NOTEBOOK_BEST_PARAMS["XGBoost"]),
    }


# ─── Do them nhung gi notebook khong in ra ───────────────────────────────────

def evaluate(model, X_test, y_test, label_encoder):
    y_pred = model.predict(X_test)
    other_code = label_encoder.transform([OTHER_LABEL])[0]

    macro = precision_recall_fscore_support(y_test, y_pred, average="macro", zero_division=0)

    # Accuracy chi tren cac dong co benh cu the (khong phai "Other")
    specific_true = []
    specific_pred = []
    for true_label, predicted_label in zip(y_test, y_pred):
        if true_label != other_code:
            specific_true.append(true_label)
            specific_pred.append(predicted_label)

    return {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision_macro": macro[0],
        "recall_macro": macro[1],
        "f1_macro": macro[2],
        "accuracy_specific": accuracy_score(specific_true, specific_pred),
        "specific_count": len(specific_true),
    }


def run_once(df, split_seed, use_notebook_params=False):
    X_train, X_test, y_train, y_test, label_encoder = build_features(df, split_seed)
    if use_notebook_params:
        models = train_with_notebook_params(X_train, y_train)
    else:
        models = train_models(X_train, y_train)

    other_code = label_encoder.transform([OTHER_LABEL])[0]
    always_other = np.full(len(y_test), other_code)
    baseline = {
        "accuracy": accuracy_score(y_test, always_other),
        "f1_macro": f1_score(y_test, always_other, average="macro", zero_division=0),
    }

    results = {}
    best_params = {}
    for name, (model, params) in models.items():
        results[name] = evaluate(model, X_test, y_test, label_encoder)
        best_params[name] = params
    return results, baseline, best_params, len(y_test)


# ─── Phan 4: model chay trong chuc nang (QD-17) ──────────────────────────────

def evaluate_app_config(df, split_seed, disease_map, yes_no_column_by_text):
    """Du doan tap test DUNG nhu app.py: tham so notebook co dinh, trung binh moi thu tu
    trieu chung, cot Yes/No suy ra tu trieu chung, species mask, cong cac lop cung benh.

    Chi cham dong cua cac loai hien tren giao dien (meo, tho bi an). Model van train tren
    tap train cua ca 8 loai nhu notebook.
    """
    X = df.drop(columns=[TARGET_COLUMN])
    y = df[TARGET_COLUMN]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=split_seed, stratify=y
    )

    label_encoder = LabelEncoder()
    y_train_encoded = label_encoder.fit_transform(y_train)
    pipeline = NotebookFeaturePipeline().fit(X_train, y_train_encoded, category_source=X)
    model = XGBClassifier(eval_metric="mlogloss", random_state=42, **NOTEBOOK_XGB_PARAMS)
    model.fit(pipeline.transform(X_train), y_train_encoded)

    class_labels = list(label_encoder.classes_)
    supported_sources = supported_species_sources(class_labels, disease_map)

    true_codes = []
    predicted_codes = []
    for index in X_test.index:
        row = X_test.loc[index]
        species_source = row["Animal_Type"]
        if species_source not in supported_sources:
            continue

        symptom_texts = []
        for column in SYMPTOM_COLUMNS:
            symptom_texts.append(row[column])
        rows = build_symptom_order_rows(row.to_dict(), symptom_texts, yes_no_column_by_text)
        weights = [1] * len(rows)
        scores = predict_disease_scores(model, pipeline, rows, weights, class_labels,
                                        species_source, disease_map)

        best_code = max(scores, key=scores.get)
        true_codes.append(disease_code_of(species_source, y_test.loc[index], disease_map))
        predicted_codes.append(best_code)

    return true_codes, predicted_codes, pipeline.selected_columns()


def summarize_app_predictions(true_codes, predicted_codes):
    labels = sorted(set(true_codes) | set(predicted_codes))
    macro = precision_recall_fscore_support(true_codes, predicted_codes, labels=labels,
                                            average="macro", zero_division=0)

    specific_true = []
    specific_pred = []
    for true_code, predicted_code in zip(true_codes, predicted_codes):
        if true_code != OTHER_CODE:
            specific_true.append(true_code)
            specific_pred.append(predicted_code)

    always_other = [OTHER_CODE] * len(true_codes)
    return {
        "count": len(true_codes),
        "accuracy": accuracy_score(true_codes, predicted_codes),
        "precision_macro": macro[0],
        "recall_macro": macro[1],
        "f1_macro": macro[2],
        "accuracy_specific": accuracy_score(specific_true, specific_pred),
        "specific_count": len(specific_true),
        "baseline_accuracy": accuracy_score(true_codes, always_other),
        "baseline_f1_macro": f1_score(true_codes, always_other, labels=labels,
                                      average="macro", zero_division=0),
    }


def build_per_class_lines(true_codes, predicted_codes):
    labels = sorted(set(true_codes))
    precision, recall, f1, support = precision_recall_fscore_support(
        true_codes, predicted_codes, labels=labels, zero_division=0
    )
    lines = []
    for position, label in enumerate(labels):
        lines.append(f"| `{label}` | {precision[position]:.2f} | {recall[position]:.2f} | "
                     f"{f1[position]:.2f} | {support[position]} |")
    return lines


def save_confusion_image(true_codes, predicted_codes, split_seed, confusion_path):
    labels = sorted(set(true_codes) | set(predicted_codes))
    figure, axes = plt.subplots(figsize=(10, 9))
    ConfusionMatrixDisplay.from_predictions(
        true_codes, predicted_codes, labels=labels,
        cmap="Blues", colorbar=False, ax=axes,
    )
    axes.set_title(f"XGBoost (QD-17) - split 80/20 seed {split_seed}, n={len(true_codes)}, co species mask")
    axes.set_xlabel("Nhan du doan")
    axes.set_ylabel("Nhan that")
    plt.setp(axes.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    plt.setp(axes.get_yticklabels(), fontsize=8)
    figure.tight_layout()
    figure.savefig(confusion_path, dpi=130)
    plt.close(figure)


def run_app_config(df):
    _, _, disease_map = load_mapping()
    yes_no_column_by_text = build_yes_no_column_by_text()

    summaries = {}
    main_detail = None
    for seed in [NOTEBOOK_SPLIT_SEED] + EXTRA_SPLIT_SEEDS:
        true_codes, predicted_codes, selected = evaluate_app_config(df, seed, disease_map, yes_no_column_by_text)
        summaries[seed] = summarize_app_predictions(true_codes, predicted_codes)
        if seed == NOTEBOOK_SPLIT_SEED:
            main_detail = (true_codes, predicted_codes, selected)
    return summaries, main_detail


# ─── Bao cao ─────────────────────────────────────────────────────────────────

def library_versions():
    return (f"Python {platform.python_version()}, scikit-learn {sklearn.__version__}, "
            f"xgboost {xgboost.__version__}, pandas {pd.__version__}, numpy {np.__version__}")


def write_report(df, main_results, baseline, best_params, test_count, seed_results, fixed_results,
                 app_summaries, app_detail, report_path, confusion_name):
    class_counts = df[TARGET_COLUMN].value_counts()
    other_count = int(class_counts[OTHER_LABEL])

    class_lines = []
    for label, count in class_counts.items():
        class_lines.append(f"| {label} | {count} |")

    main_lines = []
    for name, result in main_results.items():
        main_lines.append(
            f"| {name} | {NOTEBOOK_REPORTED[name]:.4f} | **{result['accuracy']:.4f}** | "
            f"{result['precision_macro']:.3f} | {result['recall_macro']:.3f} | {result['f1_macro']:.3f} | "
            f"{result['accuracy_specific']:.3f} (n={result['specific_count']}) |"
        )

    fixed_lines = []
    for name, result in fixed_results.items():
        fixed_lines.append(
            f"| {name} | {NOTEBOOK_REPORTED[name]:.4f} | **{result['accuracy']:.4f}** | "
            f"{result['precision_macro']:.3f} | {result['recall_macro']:.3f} | {result['f1_macro']:.3f} | "
            f"{result['accuracy_specific']:.3f} (n={result['specific_count']}) |"
        )

    params_lines = []
    for name, params in best_params.items():
        params_lines.append(f"- **{name}**: `{params}`")

    seed_lines = []
    for model_name in ["Random Forest", "XGBoost"]:
        accuracy_values = []
        f1_values = []
        for seed in seed_results:
            accuracy_values.append(seed_results[seed][model_name]["accuracy"])
            f1_values.append(seed_results[seed][model_name]["f1_macro"])
        cells = []
        for seed in seed_results:
            cells.append(f"{seed_results[seed][model_name]['accuracy']:.3f}")
        seed_lines.append(
            f"| {model_name} | " + " | ".join(cells) +
            f" | {np.mean(accuracy_values):.3f} ± {np.std(accuracy_values):.3f} | "
            f"{np.mean(f1_values):.3f} |"
        )
    seed_header = " | ".join(f"seed {seed}" for seed in seed_results)

    app_true, app_pred, app_selected = app_detail
    app_main = app_summaries[NOTEBOOK_SPLIT_SEED]
    app_seed_lines = []
    accuracy_values = []
    specific_values = []
    f1_values = []
    for seed, summary in app_summaries.items():
        accuracy_values.append(summary["accuracy"])
        specific_values.append(summary["accuracy_specific"])
        f1_values.append(summary["f1_macro"])
        app_seed_lines.append(
            f"| {seed} | {summary['count']} | {summary['baseline_accuracy']:.3f} | **{summary['accuracy']:.3f}** | "
            f"{summary['f1_macro']:.3f} | {summary['accuracy_specific']:.3f} (n={summary['specific_count']}) |"
        )
    app_seed_lines.append(
        f"| **Trung bình** | | | **{np.mean(accuracy_values):.3f} ± {np.std(accuracy_values):.3f}** | "
        f"{np.mean(f1_values):.3f} ± {np.std(f1_values):.3f} | "
        f"{np.mean(specific_values):.3f} ± {np.std(specific_values):.3f} |"
    )
    per_class_lines = build_per_class_lines(app_true, app_pred)
    selected_text = ", ".join(f"`{column}`" for column in app_selected)

    content = f"""# Tái hiện notebook Kaggle "Animal Disease Prediction EDA + XGBoost"

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_kaggle_replica.py`. Đừng sửa tay.**
> Phần 1–3: tái hiện notebook để đối chiếu số. **Phần 4: model QĐ-17 (12 bệnh + "Other") — đã được QĐ-18 thay thế trên web, chỉ giữ để so sánh.**

**Nguồn:** https://www.kaggle.com/code/jasonrobinson1/animal-disease-prediction-eda-xgboost (scriptVersionId 215716776)
**Ngày chạy:** {date.today().isoformat()}
**Thư viện:** {library_versions()}
**Dữ liệu:** cùng file `cleaned_animal_disease_prediction.csv` (431 dòng)

---

## 1. Cách notebook xử lý nhãn

Mọi bệnh chiếm **dưới 2%** (dưới 9 dòng) bị đổi thành nhãn `"Other"`:

| Nhãn | Số dòng |
|---|---|
{chr(10).join(class_lines)}

→ **{len(class_counts)} lớp**, trong đó `"Other"` chiếm **{other_count}/{len(df)} = {other_count / len(df):.1%}** dữ liệu.
Notebook **không gộp tên đồng nghĩa**: `Parvovirus` và `Canine Parvovirus` là 2 lớp khác nhau.

---

## 2. Kết quả tái hiện — đúng các bước của notebook (split 80/20, `random_state={NOTEBOOK_SPLIT_SEED}`, {test_count} dòng test)

| Model | Accuracy notebook in ra | Accuracy chạy lại | Precision (macro) | Recall (macro) | F1 (macro) | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|---|
| **Luôn đoán "Other"** (không học gì) | — | **{baseline['accuracy']:.4f}** | — | — | {baseline['f1_macro']:.3f} | 0.000 |
{chr(10).join(main_lines)}

Tham số tốt nhất RandomizedSearchCV chọn:
{chr(10).join(params_lines)}

*Khác phiên bản scikit-learn / XGBoost nên RandomizedSearchCV chọn ra tham số khác notebook → accuracy lệch. Bảng dưới loại yếu tố này.*

### 2b. Dùng đúng tham số notebook đã chọn (không tìm kiếm lại)

| Model | Accuracy notebook in ra | Accuracy chạy lại | Precision (macro) | Recall (macro) | F1 (macro) | Accuracy trên dòng **không phải** "Other" |
|---|---|---|---|---|---|---|
| **Luôn đoán "Other"** (không học gì) | — | **{baseline['accuracy']:.4f}** | — | — | {baseline['f1_macro']:.3f} | 0.000 |
{chr(10).join(fixed_lines)}

Tham số:
{chr(10).join(f"- **{name}**: `{params}`" for name, params in NOTEBOOK_BEST_PARAMS.items())}

*Số Random Forest phụ thuộc mạnh vào phiên bản scikit-learn (xem dòng "Thư viện" ở đầu file): bản mới lấy mẫu
bootstrap theo xác suất tỉ lệ với `class_weight`, bản cũ lấy mẫu đều rồi nhân trọng số. Notebook dùng
`class_weight="balanced"` nên RF chỉ tái hiện được bằng thư viện cũ — `requirements_kaggle_env.txt`.*

---

## 3. Đổi seed chia dữ liệu — cùng các bước, chỉ đổi `random_state` của `train_test_split`

| Model | {seed_header} | Accuracy trung bình | F1 macro trung bình |
|---|{"---|" * len(seed_results)}---|---|
{chr(10).join(seed_lines)}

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
{chr(10).join(app_seed_lines)}

Seed {NOTEBOOK_SPLIT_SEED}: precision / recall macro **{app_main['precision_macro']:.3f} / {app_main['recall_macro']:.3f}**,
F1 macro của "luôn đoán Other" {app_main['baseline_f1_macro']:.3f}.

### 4b. Per-class — seed {NOTEBOOK_SPLIT_SEED}

| Bệnh | Precision | Recall | F1 | Số dòng test |
|---|---|---|---|---|
{chr(10).join(per_class_lines)}

Confusion matrix: `{confusion_name}`.

### 4c. 20 feature SelectKBest chọn (fit trên tập train seed {NOTEBOOK_SPLIT_SEED})

{selected_text}

*`app.py` fit trên toàn bộ 431 dòng nên bộ 20 feature có thể lệch vài cột so với danh sách trên.*
"""

    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(content)


def parse_output_paths():
    """--suffix <ten>: ghi ra file rieng (vd. khi chay o moi truong thu vien giong Kaggle), khong de bao cao chinh."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--suffix", default="", help="hau to ten file bao cao, vd. kaggle_env")
    args = parser.parse_args()

    report_name = "kaggle_replica_metrics.md"
    confusion_name = "kaggle_confusion_matrix.png"
    if args.suffix != "":
        report_name = f"kaggle_replica_metrics_{args.suffix}.md"
        confusion_name = f"kaggle_confusion_matrix_{args.suffix}.png"
    return REPORTS_DIR / report_name, confusion_name


def main():
    report_path, confusion_name = parse_output_paths()
    print(f"Thu vien: {library_versions()}")
    df = load_and_prepare()
    print(f"So lop: {df[TARGET_COLUMN].nunique()}, ti le '{OTHER_LABEL}': "
          f"{(df[TARGET_COLUMN] == OTHER_LABEL).mean():.1%}")

    main_results, baseline, best_params, test_count = run_once(df, NOTEBOOK_SPLIT_SEED)
    print(f"\nSeed {NOTEBOOK_SPLIT_SEED} (giong notebook), {test_count} dong test:")
    print(f"  Luon doan '{OTHER_LABEL}': accuracy {baseline['accuracy']:.4f}")
    for name, result in main_results.items():
        print(f"  {name}: accuracy {result['accuracy']:.4f} (notebook {NOTEBOOK_REPORTED[name]:.4f}) | "
              f"F1 macro {result['f1_macro']:.3f} | accuracy bo '{OTHER_LABEL}' {result['accuracy_specific']:.3f}")

    fixed_results, _, _, _ = run_once(df, NOTEBOOK_SPLIT_SEED, use_notebook_params=True)
    print("\nDung dung tham so notebook da chon:")
    for name, result in fixed_results.items():
        print(f"  {name}: accuracy {result['accuracy']:.4f} (notebook {NOTEBOOK_REPORTED[name]:.4f}) | "
              f"F1 macro {result['f1_macro']:.3f} | accuracy bo '{OTHER_LABEL}' {result['accuracy_specific']:.3f}")

    print("\nDoi seed chia du lieu:")
    seed_results = {NOTEBOOK_SPLIT_SEED: main_results}
    for seed in EXTRA_SPLIT_SEEDS:
        results, _, _, _ = run_once(df, seed)
        seed_results[seed] = results
        print(f"  seed {seed}: RF {results['Random Forest']['accuracy']:.3f} | "
              f"XGB {results['XGBoost']['accuracy']:.3f}")

    print("\nCau hinh chay trong app (QD-17):")
    app_summaries, app_detail = run_app_config(df)
    for seed, summary in app_summaries.items():
        print(f"  seed {seed}: accuracy {summary['accuracy']:.3f} | F1 macro {summary['f1_macro']:.3f} | "
              f"accuracy bo '{OTHER_LABEL}' {summary['accuracy_specific']:.3f} (n={summary['count']})")
    save_confusion_image(app_detail[0], app_detail[1], NOTEBOOK_SPLIT_SEED, REPORTS_DIR / confusion_name)

    write_report(df, main_results, baseline, best_params, test_count, seed_results, fixed_results,
                 app_summaries, app_detail, report_path, confusion_name)
    print(f"\nDa ghi {report_path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
