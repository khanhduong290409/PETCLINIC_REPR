"""Danh gia model QD-18: bo han cac dong "Other", XGBoost tham so notebook, so sanh co / khong tang cuong du lieu.

Du lieu: cleaned_animal, bo cac benh < 2% (khong gom thanh "Other") -> 132 dong / 12 nhan.
Model train tren ca 132 dong (moi loai), nhung web chi chan doan cho cho -> chi so chinh la tren cho.

3 cau hinh (tang cuong chi lam tren tap train, tap test giu nguyen):
  - Khong tang cuong
  - Hoan vi trieu chung
  - Hoan vi trieu chung + nhieu so

Du doan DUNG nhu app.py: trung binh moi thu tu trieu chung, cot Yes/No suy ra, species mask,
cong Parvovirus + Canine Parvovirus thanh parvo.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/train_no_other.py
Xuat: ai_service/reports/no_other_metrics.md (SINH TU DONG)
      ai_service/reports/no_other_confusion_dog.png
"""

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
from sklearn.metrics import (  # noqa: E402
    ConfusionMatrixDisplay,
    accuracy_score,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.preprocessing import LabelEncoder  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from kaggle_pipeline import (  # noqa: E402
    NOISE_RATIO,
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
    supported_species_sources,
)
from load_cleaned_animal import load_mapping  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "ai_service" / "reports"
REPORT_PATH = REPORTS_DIR / "no_other_metrics.md"
CONFUSION_NAME = "no_other_confusion_dog.png"

SPLIT_SEEDS = [42, 0, 1, 2, 3]   # giong train_kaggle_replica.py
RANDOM_STATE = 42
DOG_SOURCE = "Dog"

# Ma cau hinh -> ten hien trong bao cao. Thu tu = thu tu uu tien khi hoa (don gian truoc)
AUGMENTATION_CONFIGS = {
    "none": "Không tăng cường",
    "permute": "Hoán vị triệu chứng",
    "permute_noise": "Hoán vị + nhiễu số",
}


# ─── Train va du doan ────────────────────────────────────────────────────────

def train_model(train_df, all_X, config, split_seed):
    """Tang cuong tap train theo cau hinh, fit pipeline + XGBoost. Tra ve model, pipeline, nhan, so dong train."""
    if config == "permute":
        train_df = augment_training_rows(train_df, split_seed, add_noise=False)
    elif config == "permute_noise":
        train_df = augment_training_rows(train_df, split_seed, add_noise=True)

    X_train = train_df.drop(columns=[TARGET_COLUMN])
    label_encoder = LabelEncoder()
    y_train_encoded = label_encoder.fit_transform(train_df[TARGET_COLUMN])

    # Giong notebook: LabelEncoder cua cot nhom fit tren gia tri cua ca train lan test
    pipeline = NotebookFeaturePipeline().fit(X_train, y_train_encoded, category_source=all_X)
    model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **NOTEBOOK_XGB_PARAMS)
    model.fit(pipeline.transform(X_train), y_train_encoded)
    return model, pipeline, list(label_encoder.classes_), len(train_df)


def most_common_code_by_species(train_df, disease_map):
    """Muc doan bua: benh pho bien nhat cua tung loai trong tap train (hoa -> ma nho nhat)."""
    counts_by_species = {}
    for species_source, label in zip(train_df["Animal_Type"], train_df[TARGET_COLUMN]):
        code = disease_code_of(species_source, label, disease_map)
        if code is None:
            continue
        if species_source not in counts_by_species:
            counts_by_species[species_source] = {}
        counts = counts_by_species[species_source]
        counts[code] = counts.get(code, 0) + 1

    result = {}
    for species_source, counts in counts_by_species.items():
        best_code = None
        best_count = -1
        for code in sorted(counts):
            if counts[code] > best_count:
                best_code = code
                best_count = counts[code]
        result[species_source] = best_code
    return result


def predict_test_rows(model, pipeline, class_labels, test_df, disease_map, yes_no_column_by_text):
    """Du doan tung dong test dung nhu app.py. Bo dong cua loai khong co benh nao trong model (meo)."""
    supported_sources = supported_species_sources(class_labels, disease_map)

    predictions = []
    for index in test_df.index:
        row = test_df.loc[index]
        species_source = row["Animal_Type"]
        if species_source not in supported_sources:
            continue

        symptom_texts = []
        for column in SYMPTOM_COLUMNS:
            symptom_texts.append(row[column])
        base_row = row.drop(labels=[TARGET_COLUMN]).to_dict()
        rows = build_symptom_order_rows(base_row, symptom_texts, yes_no_column_by_text)
        weights = [1] * len(rows)
        scores = predict_disease_scores(model, pipeline, rows, weights, class_labels,
                                        species_source, disease_map)

        predictions.append({
            "species": species_source,
            "true": disease_code_of(species_source, row[TARGET_COLUMN], disease_map),
            "predicted": max(scores, key=scores.get),
        })
    return predictions


# ─── Chi so ──────────────────────────────────────────────────────────────────

def score(true_codes, predicted_codes):
    labels = sorted(set(true_codes) | set(predicted_codes))
    return {
        "count": len(true_codes),
        "accuracy": accuracy_score(true_codes, predicted_codes),
        "f1_macro": f1_score(true_codes, predicted_codes, labels=labels, average="macro", zero_division=0),
    }


def summarize_seed(predictions, baseline_by_species):
    """Chi so tren cho va tren moi loai, kem muc doan bua cua tung nhom."""
    all_true = []
    all_pred = []
    all_baseline = []
    dog_true = []
    dog_pred = []
    dog_baseline = []
    for item in predictions:
        baseline_code = baseline_by_species[item["species"]]
        all_true.append(item["true"])
        all_pred.append(item["predicted"])
        all_baseline.append(baseline_code)
        if item["species"] == DOG_SOURCE:
            dog_true.append(item["true"])
            dog_pred.append(item["predicted"])
            dog_baseline.append(baseline_code)

    return {
        "dog": score(dog_true, dog_pred),
        "dog_baseline": score(dog_true, dog_baseline),
        "all": score(all_true, all_pred),
        "all_baseline": score(all_true, all_baseline),
        "dog_true": dog_true,
        "dog_pred": dog_pred,
    }


def run_all(df):
    _, _, disease_map = load_mapping()
    yes_no_column_by_text = build_yes_no_column_by_text()
    all_X = df.drop(columns=[TARGET_COLUMN])

    # results[config][seed] = summary
    results = {}
    train_sizes = {}
    for config in AUGMENTATION_CONFIGS:
        results[config] = {}

    for seed in SPLIT_SEEDS:
        train_df, test_df = train_test_split(df, test_size=0.2, random_state=seed,
                                             stratify=df[TARGET_COLUMN])
        baseline_by_species = most_common_code_by_species(train_df, disease_map)

        for config in AUGMENTATION_CONFIGS:
            model, pipeline, class_labels, train_size = train_model(train_df, all_X, config, seed)
            predictions = predict_test_rows(model, pipeline, class_labels, test_df,
                                            disease_map, yes_no_column_by_text)
            summary = summarize_seed(predictions, baseline_by_species)
            results[config][seed] = summary
            if seed == SPLIT_SEEDS[0]:
                train_sizes[config] = train_size
            print(f"  seed {seed:>2} | {config:<13} | train {train_size:>4} dong | "
                  f"cho {summary['dog']['accuracy']:.3f} (n={summary['dog']['count']}) | "
                  f"6 loai {summary['all']['accuracy']:.3f}")
    return results, train_sizes


def mean_and_std(results_by_seed, group, metric):
    values = []
    for summary in results_by_seed.values():
        values.append(summary[group][metric])
    return float(np.mean(values)), float(np.std(values))


def choose_best_config(results):
    """Accuracy trung binh tren cho cao nhat; hoa thi F1 macro; van hoa thi cau hinh don gian hon (dung truoc)."""
    best_config = None
    best_key = None
    for config in AUGMENTATION_CONFIGS:
        accuracy, _ = mean_and_std(results[config], "dog", "accuracy")
        f1, _ = mean_and_std(results[config], "dog", "f1_macro")
        key = (round(accuracy, 6), round(f1, 6))
        if best_key is None or key > best_key:
            best_config = config
            best_key = key
    return best_config


# ─── Bao cao ─────────────────────────────────────────────────────────────────

def library_versions():
    return (f"Python {platform.python_version()}, scikit-learn {sklearn.__version__}, "
            f"xgboost {xgboost.__version__}, pandas {pd.__version__}, numpy {np.__version__}")


def build_data_lines(df):
    lines = []
    counts = df.groupby(["Animal_Type", TARGET_COLUMN]).size()
    for (species_source, label), count in counts.items():
        lines.append(f"| {species_source} | {label} | {count} |")
    return lines


def build_summary_lines(results, group):
    """Mot dong cho moi cau hinh + mot dong muc doan bua (lay tu cau hinh dau, giong nhau o moi cau hinh)."""
    lines = []
    first_config = next(iter(AUGMENTATION_CONFIGS))
    baseline_group = group + "_baseline"

    cells = []
    for seed in SPLIT_SEEDS:
        cells.append(f"{results[first_config][seed][baseline_group]['accuracy']:.3f}")
    accuracy, accuracy_std = mean_and_std(results[first_config], baseline_group, "accuracy")
    f1, f1_std = mean_and_std(results[first_config], baseline_group, "f1_macro")
    lines.append(f"| *Đoán bệnh phổ biến nhất của loài* | " + " | ".join(cells) +
                 f" | {accuracy:.3f} ± {accuracy_std:.3f} | {f1:.3f} ± {f1_std:.3f} |")

    for config, config_name in AUGMENTATION_CONFIGS.items():
        cells = []
        for seed in SPLIT_SEEDS:
            cells.append(f"{results[config][seed][group]['accuracy']:.3f}")
        accuracy, accuracy_std = mean_and_std(results[config], group, "accuracy")
        f1, f1_std = mean_and_std(results[config], group, "f1_macro")
        lines.append(f"| {config_name} | " + " | ".join(cells) +
                     f" | **{accuracy:.3f} ± {accuracy_std:.3f}** | {f1:.3f} ± {f1_std:.3f} |")
    return lines


def pooled_dog_codes(results_by_seed):
    true_codes = []
    predicted_codes = []
    for summary in results_by_seed.values():
        true_codes.extend(summary["dog_true"])
        predicted_codes.extend(summary["dog_pred"])
    return true_codes, predicted_codes


def build_pooled_lines(results):
    """Gop du doan tren cho cua 5 seed, per-class cho tung cau hinh."""
    sections = []
    for config, config_name in AUGMENTATION_CONFIGS.items():
        true_codes, predicted_codes = pooled_dog_codes(results[config])
        labels = sorted(set(true_codes))
        precision, recall, f1, support = precision_recall_fscore_support(
            true_codes, predicted_codes, labels=labels, zero_division=0
        )
        lines = [f"**{config_name}** — accuracy gộp {accuracy_score(true_codes, predicted_codes):.3f} "
                 f"(n={len(true_codes)})", "",
                 "| Bệnh | Precision | Recall | F1 | Số dòng test (gộp) |",
                 "|---|---|---|---|---|"]
        for position, label in enumerate(labels):
            lines.append(f"| `{label}` | {precision[position]:.2f} | {recall[position]:.2f} | "
                         f"{f1[position]:.2f} | {support[position]} |")
        sections.append("\n".join(lines))
    return sections


def save_confusion_image(true_codes, predicted_codes, title, confusion_path):
    labels = sorted(set(true_codes) | set(predicted_codes))
    figure, axes = plt.subplots(figsize=(6, 5.5))
    ConfusionMatrixDisplay.from_predictions(
        true_codes, predicted_codes, labels=labels,
        cmap="Blues", colorbar=False, ax=axes,
    )
    axes.set_title(title, fontsize=9)
    axes.set_xlabel("Nhan du doan")
    axes.set_ylabel("Nhan that")
    plt.setp(axes.get_xticklabels(), rotation=30, ha="right")
    figure.tight_layout()
    figure.savefig(confusion_path, dpi=130)
    plt.close(figure)


def write_report(df, results, train_sizes, best_config):
    seed_header = " | ".join(f"seed {seed}" for seed in SPLIT_SEEDS)
    seed_divider = "---|" * len(SPLIT_SEEDS)
    dog_lines = build_summary_lines(results, "dog")
    all_lines = build_summary_lines(results, "all")
    pooled_sections = build_pooled_lines(results)

    dog_count = int((df["Animal_Type"] == DOG_SOURCE).sum())
    first_seed = SPLIT_SEEDS[0]
    dog_test_count = results[best_config][first_seed]["dog"]["count"]
    all_test_count = results[best_config][first_seed]["all"]["count"]

    size_lines = []
    for config, config_name in AUGMENTATION_CONFIGS.items():
        size_lines.append(f"| {config_name} | {train_sizes[config]} |")

    content = f"""# Model QĐ-18 — bỏ "Other", chẩn đoán cho chó, có / không tăng cường dữ liệu

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_no_other.py`. Đừng sửa tay.**

**Ngày chạy:** {date.today().isoformat()}
**Thư viện:** {library_versions()}
**Model:** XGBoost, tham số notebook cố định `{NOTEBOOK_XGB_PARAMS}`, cùng các bước xử lý của notebook (QĐ-17)
**Đánh giá:** split 80/20 stratified × {len(SPLIT_SEEDS)} seed `{SPLIT_SEEDS}`, dự đoán đúng như `app.py`
(trung bình mọi thứ tự triệu chứng, Yes/No suy ra, species mask, cộng 2 lớp parvo). `±` là độ lệch chuẩn giữa các seed.

---

## 1. Dữ liệu sau khi bỏ "Other"

Bỏ hẳn các dòng có bệnh chiếm < 2% → **{len(df)} dòng, {df[TARGET_COLUMN].nunique()} nhãn**. Chó: **{dog_count} dòng**.

| Loài | Nhãn | Số dòng |
|---|---|---|
{chr(10).join(build_data_lines(df))}

Mỗi seed: **{dog_test_count} dòng test của chó**, {all_test_count} dòng test của các loài có bệnh trong model (mèo bị bỏ: chỉ 1 dòng, không có trong mapping).

## 2. Tăng cường dữ liệu (chỉ tập train)

- **Hoán vị triệu chứng:** mỗi dòng → một bản cho mỗi cách xếp 4 triệu chứng vào `Symptom_1..4` (tối đa 24).
  Model học one-hot theo vị trí ô, còn app lấy trung bình mọi thứ tự lúc dự đoán.
- **Nhiễu số:** các bản hoán vị (trừ bản gốc) cộng nhiễu Gauss, độ lệch chuẩn = {NOISE_RATIO:.0%} độ lệch chuẩn của cột
  (`Age`, `Weight`, `Body_Temperature`, `Heart_Rate`), không thấp hơn giá trị nhỏ nhất của tập train.

| Cấu hình | Số dòng train (seed {first_seed}) |
|---|---|
{chr(10).join(size_lines)}

## 3. Kết quả trên chó — chỉ số chính (web chỉ chẩn đoán cho chó)

| Cấu hình | {seed_header} | Accuracy | F1 macro |
|---|{seed_divider}---|---|
{chr(10).join(dog_lines)}

## 4. Kết quả trên mọi loài có bệnh trong model

| Cấu hình | {seed_header} | Accuracy | F1 macro |
|---|{seed_divider}---|---|
{chr(10).join(all_lines)}

*Dê, lợn, cừu mỗi loài chỉ có 1 bệnh → species mask luôn đoán đúng. Bò, ngựa có 2 bệnh. Vì vậy số ở bảng này cao hơn
nhiều so với bảng chó mà không có nghĩa model học tốt hơn.*

## 5. Gộp dự đoán trên chó của {len(SPLIT_SEEDS)} seed — per-class

Mỗi seed chỉ có khoảng {dog_test_count} dòng test của chó, nên gộp lại để xem từng bệnh.

{(chr(10) + chr(10)).join(pooled_sections)}

## 6. Cấu hình được chọn cho `app.py`

**{AUGMENTATION_CONFIGS[best_config]}** (`{best_config}`) — accuracy trung bình trên chó cao nhất
(hòa thì xét F1 macro, vẫn hòa thì chọn cấu hình đơn giản hơn).
Confusion matrix trên chó, seed {first_seed}: `{CONFUSION_NAME}`.
"""

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    print(f"Thu vien: {library_versions()}")
    df = load_without_other()
    print(f"Du lieu bo 'Other': {len(df)} dong, {df[TARGET_COLUMN].nunique()} nhan, "
          f"cho {(df['Animal_Type'] == DOG_SOURCE).sum()} dong\n")

    results, train_sizes = run_all(df)
    best_config = choose_best_config(results)

    print("\nTrung binh tren cho:")
    for config in AUGMENTATION_CONFIGS:
        accuracy, accuracy_std = mean_and_std(results[config], "dog", "accuracy")
        f1, _ = mean_and_std(results[config], "dog", "f1_macro")
        print(f"  {config:<13}: accuracy {accuracy:.3f} ± {accuracy_std:.3f} | F1 macro {f1:.3f}")
    baseline, baseline_std = mean_and_std(results["none"], "dog_baseline", "accuracy")
    print(f"  doan bua     : accuracy {baseline:.3f} ± {baseline_std:.3f}")
    print(f"Cau hinh chon cho app: {best_config}")

    first_seed = SPLIT_SEEDS[0]
    best_seed_summary = results[best_config][first_seed]
    save_confusion_image(best_seed_summary["dog_true"], best_seed_summary["dog_pred"],
                         f"XGBoost QD-18 ({best_config}) - cho, seed {first_seed}, "
                         f"n={best_seed_summary['dog']['count']}",
                         REPORTS_DIR / CONFUSION_NAME)

    write_report(df, results, train_sizes, best_config)
    print(f"\nDa ghi {REPORT_PATH.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
