"""Kiem tra so 0.620 cua no_other_metrics.md (QD-18): phu thuoc 5 seed va dong trung den dau.

Goi dung ham cua train_no_other.py (KHONG sua, khong ghi de bao cao cu), cau hinh "permute", chi doi:
  - chay 60 seed (0..59) thay vi 5 seed
  - tach rieng cac dong test cho co ban sao y het trong tap train
Dong thoi doi chieu voi scenario_eval.CurrentWebModel tren cung cach chia, de chac khung do moi khong sai.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/check_no_other_seeds.py
Xuat: ai_service/reports/no_other_seed_check.md (SINH TU DONG)
"""

import sys
from datetime import date

import numpy as np
from sklearn.model_selection import train_test_split

import kaggle_pipeline
import scenario_eval as evaluation
import train_no_other
from kaggle_pipeline import TARGET_COLUMN

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = evaluation.AI_SERVICE_DIR / "reports" / "no_other_seed_check.md"
ORIGINAL_SEEDS = [42, 0, 1, 2, 3]
ALL_SEEDS = list(range(60))


def run_seed(df, groups, seed):
    _, _, disease_map = train_no_other.load_mapping()
    yes_no_column_by_text = train_no_other.build_yes_no_column_by_text()
    all_X = df.drop(columns=[TARGET_COLUMN])

    train_df, test_df = train_test_split(df, test_size=0.2, random_state=seed, stratify=df[TARGET_COLUMN])
    dog_test = test_df[test_df["Animal_Type"] == evaluation.DOG_SOURCE]
    model, pipeline, class_labels, _ = train_no_other.train_model(train_df, all_X, "permute", seed)
    predictions = train_no_other.predict_test_rows(model, pipeline, class_labels, dog_test,
                                                   disease_map, yes_no_column_by_text)
    train_groups = set(groups[train_df.index])

    web_model = evaluation.CurrentWebModel().fit(train_df.sort_index())
    result = {"hits": [], "duplicate": [], "parvo_hits": [], "web_hits": []}
    for (index, row), item in zip(dog_test.iterrows(), predictions):
        result["hits"].append(item["true"] == item["predicted"])
        result["parvo_hits"].append(item["true"] == "parvo")
        result["duplicate"].append(groups[index] in train_groups)
        web_scores = web_model.predict_scores(evaluation.build_request(row, "full"))
        result["web_hits"].append(evaluation.top_code(web_scores) == item["true"])
    return result


def seed_group_row(name, results, seeds):
    accuracies = []
    web_accuracies = []
    clean_hits = []
    clean_parvo_hits = []
    for seed in seeds:
        result = results[seed]
        accuracies.append(np.mean(result["hits"]))
        web_accuracies.append(np.mean(result["web_hits"]))
        for position, is_duplicate in enumerate(result["duplicate"]):
            if not is_duplicate:
                clean_hits.append(result["hits"][position])
                clean_parvo_hits.append(result["parvo_hits"][position])
    return (f"| {name} | {np.mean(accuracies):.3f} ± {np.std(accuracies):.3f} | {np.mean(clean_hits):.3f} | "
            f"{np.mean(clean_parvo_hits):.3f} | {np.mean(web_accuracies):.3f} |")


def notebook_duplicate_line():
    """Dong trung trong 431 dong cua model notebook, o dung lan chia seed 42."""
    df = kaggle_pipeline.load_and_prepare()
    groups = np.array(evaluation.duplicate_groups(df))
    train_df, test_df = train_test_split(df, test_size=0.2, random_state=42, stratify=df[TARGET_COLUMN])
    train_groups = set(groups[train_df.index])
    leaked = [groups[index] in train_groups for index in test_df.index]
    return (f"431 dòng có {len(df) - len(set(groups))} dòng là bản sao của dòng khác; ở lần chia seed 42, "
            f"{sum(leaked)}/{len(test_df)} dòng test có bản sao trong tập train.")


def main():
    df = evaluation.load_rows()
    groups = np.array(evaluation.duplicate_groups(df))
    results = {}
    for seed in ALL_SEEDS:
        results[seed] = run_seed(df, groups, seed)

    other_seeds = [seed for seed in ALL_SEEDS if seed not in ORIGINAL_SEEDS]
    duplicate_hits = []
    for result in results.values():
        for hit, is_duplicate in zip(result["hits"], result["duplicate"]):
            if is_duplicate:
                duplicate_hits.append(hit)

    # Neu boc ngau nhien 5 seed trong 60 thi may man bang 5 seed cu bao nhieu phan tram
    accuracies = [np.mean(results[seed]["hits"]) for seed in ALL_SEEDS]
    original_mean = np.mean([np.mean(results[seed]["hits"]) for seed in ORIGINAL_SEEDS])
    rng = np.random.default_rng(0)
    lucky = 0
    draw_count = 20000
    for _ in range(draw_count):
        if rng.choice(accuracies, 5, replace=False).mean() >= original_mean - 1e-9:
            lucky += 1

    lines = ["# Kiểm tra số 0.620 của QĐ-18: 5 seed và dòng trùng", "",
             "> ⚠️ **File này sinh tự động bởi `ai_service/scripts/check_no_other_seeds.py`. Đừng sửa tay.**", "",
             f"**Ngày chạy:** {date.today()} · Gọi đúng hàm của `train_no_other.py`, cấu hình hoán vị triệu chứng, "
             "kịch bản đủ chỉ số, chỉ tính trên chó.", "",
             "| Nhóm seed | Accuracy (cách đo cũ) | Bỏ dòng test có bản sao trong train | Luôn đoán parvo trên cùng các dòng đó | "
             "Khung đo mới (`scenario_eval.py`) trên cùng cách chia |", "|---|---|---|---|---|",
             seed_group_row("5 seed của báo cáo (42, 0, 1, 2, 3)", results, ORIGINAL_SEEDS),
             seed_group_row(f"{len(other_seeds)} seed còn lại trong 0..59", results, other_seeds),
             seed_group_row("Cả 60 seed", results, ALL_SEEDS), "",
             f"- Dòng test có bản sao trong train: đúng {np.mean(duplicate_hits):.3f} (n={len(duplicate_hits)}, gộp 60 seed).",
             f"- Bốc ngẫu nhiên 5 seed trong 60 ({draw_count} lần): {100 * lucky / draw_count:.1f}% số lần đạt ≥ {original_mean:.3f}.",
             f"- Model notebook (QĐ-17): {notebook_duplicate_line()}"]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
