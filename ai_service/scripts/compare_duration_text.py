"""Thi nghiem: bo cot chu Duration (chi giu Duration_Num) co lam model web QD-18 tot hon khong.

Notebook tach so ngay ra Duration_Num nhung khong xoa cot chu Duration, nen cot chu bi one-hot them
(Duration_5 days, Duration_2 weeks...) -> cung mot thong tin vao model hai lan.

Cach do: giong het QD-18 (scenario_eval.py) - 5-fold gom nhom dong trung x 10 lan tren dong cho,
3 kich ban nhap lieu. Hai model dung CUNG cach chia nen so sanh tung dong duoc.

Tieu chi chap nhan (ghi truoc khi chay, khong doi sau khi thay so), kich ban chu nuoi:
  accuracy va F1 macro KHONG thap hon, log loss KHONG cao hon model hien tai.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/compare_duration_text.py
Xuat: ai_service/reports/duration_text_comparison.md (SINH TU DONG)
"""

import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.preprocessing import LabelEncoder

import scenario_eval as evaluation
from kaggle_pipeline import (
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    load_without_other,
)
from scenario_eval import RANDOM_STATE, REPEAT_SEEDS, SCENARIOS, CurrentWebModel

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = Path(__file__).resolve().parents[1] / "reports" / "duration_text_comparison.md"

METRICS = [
    ("accuracy", "Accuracy"),
    ("f1_macro", "F1 macro"),
    ("top2", "Top-2"),
    ("log_loss", "Log loss"),
    ("parvo_share", "Tỉ lệ đoán parvo"),
]


class NoDurationTextPipeline(NotebookFeaturePipeline):
    """Giong NotebookFeaturePipeline nhung bo cot chu Duration truoc khi xu ly.

    Duration_Num da duoc tach o add_derived_columns, nen bo cot chu khong mat thong tin.
    De o day (khong sua kaggle_pipeline.py) de file do giu nguyen so dong nhu hinh trong tieu luan.
    """

    def fit(self, X, y_encoded, category_source):
        return super().fit(drop_duration_text(X), y_encoded, drop_duration_text(category_source))

    def transform(self, X):
        return super().transform(drop_duration_text(X))


def drop_duration_text(X):
    if "Duration" in X.columns:
        return X.drop(columns=["Duration"])
    return X


def make_current_model():
    return CurrentWebModel()


def make_no_duration_text_model():
    return CurrentWebModel(pipeline_class=NoDurationTextPipeline)


def selected_features(pipeline_class):
    """20 feature SelectKBest chon khi train tren toan bo du lieu (giong app.py)."""
    df = load_without_other()
    augmented = augment_training_rows(df, RANDOM_STATE, add_noise=False)
    X = augmented.drop(columns=[TARGET_COLUMN])
    y = LabelEncoder().fit_transform(augmented[TARGET_COLUMN])
    pipeline = pipeline_class().fit(X, y, category_source=X)
    return pipeline.selected_columns()


def correct_by_seed(results):
    """seed -> mang 0/1 dung/sai theo tung dong, cung thu tu dong o ca hai model."""
    correct = {}
    for seed, items in results.items():
        values = []
        for true_code, scores in items:
            values.append(1 if evaluation.top_code(scores) == true_code else 0)
        correct[seed] = np.array(values)
    return correct


def accuracy_difference(results_new, results_old):
    """Chenh accuracy moi - cu theo tung lan chia."""
    new_correct = correct_by_seed(results_new)
    old_correct = correct_by_seed(results_old)
    differences = []
    for seed in REPEAT_SEEDS:
        differences.append(new_correct[seed].mean() - old_correct[seed].mean())
    return np.array(differences)


def format_value(summary, metric):
    mean, std = summary[metric]
    return f"{mean:.3f} ± {std:.3f}"


def main():
    started = time.time()
    df = evaluation.load_rows()

    print("Model hien tai (giu cot chu Duration)...")
    results_old = evaluation.run_cv(df, make_current_model)
    print("Model bo cot chu Duration...")
    results_new = evaluation.run_cv(df, make_no_duration_text_model)

    lines = [
        "# Bỏ cột chữ `Duration` khỏi model web QĐ-18 — thí nghiệm",
        "",
        "> File này sinh tự động bởi `ai_service/scripts/compare_duration_text.py`. Đừng sửa tay.",
        "",
        f"**Ngày chạy:** {date.today().isoformat()} · **Cách chia:** 5-fold gom nhóm dòng trùng × "
        f"{len(REPEAT_SEEDS)} lần trên dòng chó, giống `scenario_eval.py`",
        "",
        "- **Hiện tại:** giống notebook — có cả `Duration_Num` lẫn one-hot chữ gốc (`Duration_5 days`...)",
        "- **Bỏ cột chữ:** chỉ giữ `Duration_Num` (`\"2 weeks\"` → 14)",
        "",
        "**Tiêu chí chấp nhận (đặt trước khi chạy), kịch bản chủ nuôi:** accuracy và F1 macro không thấp hơn, "
        "log loss không cao hơn model hiện tại.",
        "",
    ]

    verdict = None
    for scenario, info in SCENARIOS.items():
        summary_old = evaluation.summarize(results_old[scenario])
        summary_new = evaluation.summarize(results_new[scenario])
        differences = accuracy_difference(results_new[scenario], results_old[scenario])
        better_seeds = int((differences > 0).sum())
        worse_seeds = int((differences < 0).sum())

        lines.append(f"## {info['name']}")
        lines.append("")
        lines.append("| Chỉ số | Hiện tại | Bỏ cột chữ |")
        lines.append("|---|---|---|")
        for metric, label in METRICS:
            lines.append(f"| {label} | {format_value(summary_old, metric)} | {format_value(summary_new, metric)} |")
        lines.append("")
        lines.append(f"Chênh accuracy (bỏ − hiện tại) theo từng lần chia: trung bình {differences.mean():+.3f}, "
                     f"tốt hơn {better_seeds}/{len(REPEAT_SEEDS)} lần, kém hơn {worse_seeds}/{len(REPEAT_SEEDS)} lần.")
        lines.append("")

        if scenario == "owner":
            passed_accuracy = summary_new["accuracy"][0] >= summary_old["accuracy"][0]
            passed_f1 = summary_new["f1_macro"][0] >= summary_old["f1_macro"][0]
            passed_log_loss = summary_new["log_loss"][0] <= summary_old["log_loss"][0]
            verdict = [("Accuracy không thấp hơn", passed_accuracy),
                       ("F1 macro không thấp hơn", passed_f1),
                       ("Log loss không cao hơn", passed_log_loss)]

    lines.append("## Kết luận theo tiêu chí")
    lines.append("")
    all_passed = True
    for name, passed in verdict:
        mark = "Đạt" if passed else "Không đạt"
        lines.append(f"- {name}: **{mark}**")
        if not passed:
            all_passed = False
    lines.append("")
    if all_passed:
        lines.append("→ **Đạt cả 3 tiêu chí.** Có thể cân nhắc dùng cho web (người dùng quyết định).")
    else:
        lines.append("→ **Không đạt đủ tiêu chí.** Giữ model hiện tại.")
    lines.append("")

    lines.append("## 20 feature được chọn khi train trên toàn bộ dữ liệu")
    lines.append("")
    old_features = selected_features(NotebookFeaturePipeline)
    new_features = selected_features(NoDurationTextPipeline)
    lines.append("| | Feature |")
    lines.append("|---|---|")
    lines.append(f"| Hiện tại | {', '.join(old_features)} |")
    lines.append(f"| Bỏ cột chữ | {', '.join(new_features)} |")
    lines.append("")
    added = [feature for feature in new_features if feature not in old_features]
    removed = [feature for feature in old_features if feature not in new_features]
    lines.append(f"Thêm vào: {', '.join(added) if added else '(không)'} · "
                 f"Bị thay ra: {', '.join(removed) if removed else '(không)'}")
    lines.append("")
    lines.append(f"*Thời gian chạy: {time.time() - started:.0f} giây.*")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
