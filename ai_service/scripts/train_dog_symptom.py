"""Thi nghiem thay model web QD-18 bang model co trieu chung (dog_symptom_model.py), chi cho.

Plan duoc nguoi dung duyet 2026-11-23. Chon cau hinh bang NESTED CV:
  - Vong ngoai: 5-fold gom nhom dong trung x 10 lan (giong het scenario_eval.py)
  - Vong trong: CHI tren tap train cua vong ngoai, 5-fold x INNER_SEEDS, chon cau hinh theo
    F1 macro kich ban chu nuoi; hoa -> F1 trung binh ba kich ban; van hoa -> don gian hon (dung truoc)
  - Cau hinh duoc chon do tren tap test vong ngoai chua tung dung de chon
Dong dong nghia (QD-16) chi vao tap TRAIN, khong bao gio vao test.

Nguong nhan dinh truoc (khong doi sau khi thay so), kich ban chu nuoi:
  accuracy VA F1 macro cao hon ca muc nen lan model hien tai, log loss < muc nen (luon parvo)

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/train_dog_symptom.py
Xuat: ai_service/reports/dog_symptom_metrics.md (SINH TU DONG)
"""

import sys
import time
from datetime import date

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import StratifiedGroupKFold

import scenario_eval as evaluation
from dog_symptom_model import DogSymptomModel
from kaggle_pipeline import DATA_PATH, TARGET_COLUMN, add_derived_columns
from scenario_eval import (
    DISEASES,
    DOG_SOURCE,
    FOLD_COUNT,
    REPEAT_SEEDS,
    SCENARIOS,
    CurrentWebModel,
    MajorityModel,
)

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = evaluation.AI_SERVICE_DIR / "reports" / "dog_symptom_metrics.md"
EXTRA_LABELS = ["Distemper", "Canine Cough", "Bordetella Infection"]
INNER_SEEDS = [0, 1]
BOOTSTRAP_DRAWS = 5000
# Hieu chinh xac suat: > 1 lam model bot tu tin, khong doi benh dung dau
TEMPERATURES = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]
JOBS = 6

# Thu tu = thu tu don gian -> phuc tap, dung de pha hoa
ALGORITHMS = ["lr_strong", "lr", "nb", "rf", "xgb"]
FEATURE_MISSING = [("S", "median"), ("O", "median"), ("O", "mask"), ("OG", "median"),
                   ("F", "median"), ("F", "mask"), ("F", "separate")]


def all_configs():
    configs = []
    for feature_set, missing in FEATURE_MISSING:
        for algorithm in ALGORITHMS:
            for balanced in (False, True):
                for use_extra in (False, True):
                    configs.append((feature_set, missing, algorithm, balanced, use_extra))
    return configs


CONFIGS = all_configs()


def config_name(config):
    feature_set, missing, algorithm, balanced, use_extra = config
    parts = [feature_set, missing, algorithm]
    if balanced:
        parts.append("cân bằng")
    if use_extra:
        parts.append("+4 dòng")
    return " / ".join(parts)


# ─── Du lieu dang ban ghi ────────────────────────────────────────────────────

def to_records(rows):
    """Ban ghi du o cua tung dong; kich ban thieu o thi xoa truong luc du doan."""
    records = []
    labels = []
    for _, row in rows.iterrows():
        request = evaluation.build_request(row, "full")
        records.append(request.model_dump())
        labels.append(evaluation.dog_code(row))
    return records, labels


def mask_for_scenario(record, scenario):
    masked = dict(record)
    for field in SCENARIOS["full"]["fields"]:
        if field not in SCENARIOS[scenario]["fields"]:
            masked[field] = None
    return masked


def load_data():
    df = evaluation.load_rows()
    dogs = df[df["Animal_Type"] == DOG_SOURCE]
    records, labels = to_records(dogs)
    raw = add_derived_columns(pd.read_csv(DATA_PATH))
    extra = raw[(raw["Animal_Type"] == DOG_SOURCE) & raw[TARGET_COLUMN].isin(EXTRA_LABELS)]
    extra_records, extra_labels = to_records(extra)
    return {"df": df, "records": records, "labels": labels,
            "groups": evaluation.duplicate_groups(dogs), "fold_labels": list(dogs[TARGET_COLUMN]),
            "extra_records": extra_records, "extra_labels": extra_labels}


# ─── Chay mot cau hinh ───────────────────────────────────────────────────────

def fit_config(config, data, positions):
    feature_set, missing, algorithm, balanced, use_extra = config
    records = [data["records"][position] for position in positions]
    labels = [data["labels"][position] for position in positions]
    if use_extra:
        records = records + data["extra_records"]
        labels = labels + data["extra_labels"]
    return DogSymptomModel(feature_set, algorithm, balanced, missing).fit(records, labels)


def predict_positions(model, data, positions):
    """scenario -> danh sach (vi tri dong, nhan that, dict xac suat)."""
    result = {}
    for scenario in SCENARIOS:
        records = [mask_for_scenario(data["records"][position], scenario) for position in positions]
        probabilities = model.predict_proba(records)
        items = []
        for position, row in zip(positions, probabilities):
            scores = {code: float(value) for code, value in zip(model.classes, row)}
            items.append((position, data["labels"][position], scores))
        result[scenario] = items
    return result


def inner_folds(data, positions, seed):
    labels = [data["fold_labels"][position] for position in positions]
    groups = [data["groups"][position] for position in positions]
    splitter = StratifiedGroupKFold(n_splits=FOLD_COUNT, shuffle=True, random_state=seed)
    for train, test in splitter.split(positions, labels, groups):
        yield [positions[i] for i in train], [positions[i] for i in test]


def cross_validate(config, data, positions, seeds):
    """F1 macro cua tung kich ban, trung binh cac lan chia (gop du doan trong tung lan)."""
    f1_by_scenario = {scenario: [] for scenario in SCENARIOS}
    for seed in seeds:
        pooled = {scenario: [] for scenario in SCENARIOS}
        for train, test in inner_folds(data, positions, seed):
            predictions = predict_positions(fit_config(config, data, train), data, test)
            for scenario in SCENARIOS:
                pooled[scenario].extend(item[1:] for item in predictions[scenario])
        for scenario in SCENARIOS:
            f1_by_scenario[scenario].append(evaluation.seed_metrics(pooled[scenario])["f1_macro"])
    return {scenario: float(np.mean(values)) for scenario, values in f1_by_scenario.items()}


def select_config(data, positions, seeds):
    best_config = None
    best_key = None
    for config in CONFIGS:
        f1 = cross_validate(config, data, positions, seeds)
        key = (round(f1["owner"], 6), round(float(np.mean(list(f1.values()))), 6))
        if best_key is None or key > best_key:
            best_key = key
            best_config = config
    return best_config


def apply_temperature(scores, temperature):
    scaled = {}
    for code, value in scores.items():
        scaled[code] = max(value, 1e-9) ** (1.0 / temperature)
    total = sum(scaled.values())
    return {code: value / total for code, value in scaled.items()}


def select_temperature(config, data, positions):
    """Nhiet do cho log loss thap nhat tren du doan vong trong (kich ban chu nuoi)."""
    items = []
    for seed in INNER_SEEDS:
        for train, test in inner_folds(data, positions, seed):
            predictions = predict_positions(fit_config(config, data, train), data, test)
            items.extend(item[1:] for item in predictions["owner"])
    best_temperature = None
    best_loss = None
    for temperature in TEMPERATURES:
        scaled = [(true_code, apply_temperature(scores, temperature)) for true_code, scores in items]
        loss = evaluation.seed_metrics(scaled)["log_loss"]
        if best_loss is None or loss < best_loss:
            best_loss = loss
            best_temperature = temperature
    return best_temperature


def outer_splits(data):
    """(seed, train_positions, test_positions) - dung cach chia cua scenario_eval.dog_folds."""
    dogs = data["df"][data["df"]["Animal_Type"] == DOG_SOURCE]
    splits = []
    for seed in REPEAT_SEEDS:
        for train_df, test_df in evaluation.dog_folds(data["df"], seed):
            test = [dogs.index.get_loc(index) for index in test_df.index]
            train = [position for position in range(len(dogs)) if position not in test]
            splits.append((seed, train, test))
    return splits


def run_outer(data, seed, train, test):
    """Mot fold ngoai: do MOI cau hinh (bang mo ta) va chon cau hinh bang vong trong (so nested)."""
    by_config = {}
    for config in CONFIGS:
        by_config[config] = predict_positions(fit_config(config, data, train), data, test)
    chosen = select_config(data, train, INNER_SEEDS)
    temperature = select_temperature(chosen, data, train)
    calibrated = {}
    for scenario in SCENARIOS:
        calibrated[scenario] = [(position, true_code, apply_temperature(scores, temperature))
                                for position, true_code, scores in by_config[chosen][scenario]]
    return seed, by_config, chosen, calibrated, temperature


# ─── Tong hop ────────────────────────────────────────────────────────────────

def empty_runs():
    return {scenario: {seed: [] for seed in REPEAT_SEEDS} for scenario in SCENARIOS}


def summarize_runs(runs):
    """runs[scenario][seed] = [(position, nhan, xac suat)]"""
    summary = {}
    for scenario, by_seed in runs.items():
        stripped = {seed: [item[1:] for item in items] for seed, items in by_seed.items()}
        summary[scenario] = evaluation.summarize(stripped)
    return summary


def row_correctness(by_seed):
    """Ti le doan dung cua tung dong qua 10 lan chia -> bootstrap theo DONG, don vi doc lap that su."""
    hits = {}
    for items in by_seed.values():
        for position, true_code, scores in items:
            hits.setdefault(position, []).append(evaluation.top_code(scores) == true_code)
    return np.array([np.mean(hits[position]) for position in sorted(hits)])


def bootstrap_difference(runs_a, runs_b, groups):
    """Chenh accuracy a - b va khoang 95%, boc lai theo nhom dong trung."""
    difference = row_correctness(runs_a) - row_correctness(runs_b)
    groups = np.array(groups)
    unique_groups = np.unique(groups)
    rng = np.random.default_rng(0)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        picked = rng.choice(unique_groups, len(unique_groups), replace=True)
        values = np.concatenate([difference[groups == group] for group in picked])
        draws.append(values.mean())
    return float(difference.mean()), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def run_reference(data, make_model):
    """Muc nen / model hien tai, cung cach chia, giu vi tri dong de bootstrap."""
    dogs = data["df"][data["df"]["Animal_Type"] == DOG_SOURCE]
    runs = empty_runs()
    for seed in REPEAT_SEEDS:
        for train_df, test_df in evaluation.dog_folds(data["df"], seed):
            model = make_model().fit(train_df)
            for index, row in test_df.iterrows():
                for scenario in SCENARIOS:
                    scores = model.predict_scores(evaluation.build_request(row, scenario))
                    runs[scenario][seed].append((dogs.index.get_loc(index), evaluation.dog_code(row), scores))
    return runs


def pair(values):
    return f"{values[0]:.3f} ± {values[1]:.3f}"


def summary_row(name, scenario, summary):
    return (f"| {name} | {SCENARIOS[scenario]['name']} | {pair(summary['accuracy'])} | {pair(summary['precision_macro'])} | "
            f"{pair(summary['recall_macro'])} | {pair(summary['f1_macro'])} | {summary['top2'][0]:.3f} | "
            f"{summary['log_loss'][0]:.2f} | {summary['parvo_share'][0]:.2f} |")


SUMMARY_HEADER = ["| Model | Kịch bản | Accuracy | Precision macro | Recall macro | F1 macro | Top-2 | Log loss | Tỉ lệ ra parvo |",
                  "|---|---|---|---|---|---|---|---|---|"]


def main():
    started = time.time()
    data = load_data()
    print(f"{len(data['records'])} dong cho, {len(data['extra_records'])} dong dong nghia, {len(CONFIGS)} cau hinh")

    references = {"Mức nền (luôn parvo)": run_reference(data, MajorityModel),
                  "Model web hiện tại (QĐ-18)": run_reference(data, CurrentWebModel)}
    print(f"Xong model tham chieu ({time.time() - started:.0f}s)", flush=True)

    outputs = Parallel(n_jobs=JOBS, verbose=5)(
        delayed(run_outer)(data, seed, train, test) for seed, train, test in outer_splits(data))

    config_runs = {config: empty_runs() for config in CONFIGS}
    nested_runs = empty_runs()
    chosen_counts = {}
    calibrated_runs = empty_runs()
    temperatures = []
    for seed, by_config, chosen, calibrated, temperature in outputs:
        temperatures.append(temperature)
        chosen_counts[chosen] = chosen_counts.get(chosen, 0) + 1
        for scenario in SCENARIOS:
            nested_runs[scenario][seed].extend(by_config[chosen][scenario])
            calibrated_runs[scenario][seed].extend(calibrated[scenario])
            for config in CONFIGS:
                config_runs[config][scenario][seed].extend(by_config[config][scenario])

    config_summaries = {config: summarize_runs(runs) for config, runs in config_runs.items()}
    reference_summaries = {name: summarize_runs(runs) for name, runs in references.items()}
    nested_summary = summarize_runs(nested_runs)
    calibrated_summary = summarize_runs(calibrated_runs)

    # Cau hinh cuoi cung = cung quy trinh chon, chay tren ca 48 dong (so cua no la lac quan, so trung thuc la nested)
    final_config = None
    final_key = None
    for config in CONFIGS:
        f1 = {scenario: config_summaries[config][scenario]["f1_macro"][0] for scenario in SCENARIOS}
        key = (round(f1["owner"], 6), round(float(np.mean(list(f1.values()))), 6))
        if final_key is None or key > final_key:
            final_key = key
            final_config = config

    lines = ["# Model cờ triệu chứng cho chó — thí nghiệm thay model web QĐ-18", "",
             "> ⚠️ **File này sinh tự động bởi `ai_service/scripts/train_dog_symptom.py`. Đừng sửa tay.**", "",
             f"**Ngày chạy:** {date.today()} · {len(CONFIGS)} cấu hình · 5-fold gom nhóm dòng trùng × {len(REPEAT_SEEDS)} lần, "
             f"chọn cấu hình bằng nested CV (vòng trong 5-fold × {len(INNER_SEEDS)}).", "",
             "Tên cấu hình: bộ feature (S = triệu chứng, O = + tuổi, cân, số ngày, OG = O + giống, giới tính, "
             "F = O + nhiệt độ, nhịp tim) / xử lý ô trống / thuật toán / cân bằng lớp / +4 dòng đồng nghĩa.", "",
             "## 1. Kết quả trung thực (nested CV) so với mốc", ""] + SUMMARY_HEADER
    for name, summary in reference_summaries.items():
        for scenario in SCENARIOS:
            lines.append(summary_row(name, scenario, summary[scenario]))
    for scenario in SCENARIOS:
        lines.append(summary_row("**Nested: cấu hình do vòng trong chọn**", scenario, nested_summary[scenario]))
    for scenario in SCENARIOS:
        lines.append(summary_row("**Nested + hiệu chỉnh xác suất**", scenario, calibrated_summary[scenario]))
    temperature_text = ", ".join(f"{value}: {temperatures.count(value)}" for value in TEMPERATURES)
    lines += ["", f"Nhiệt độ vòng trong chọn (số fold): {temperature_text}."]

    lines += ["", "Chênh accuracy, khoảng 95% (bootstrap theo dòng; khoảng chứa 0 = chưa chắc khác nhau):", "",
              "| So với | Kịch bản | Nested − mốc | Khoảng 95% |", "|---|---|---|---|"]
    for name, runs in references.items():
        for scenario in SCENARIOS:
            mean, low, high = bootstrap_difference(nested_runs[scenario], runs[scenario], data["groups"])
            lines.append(f"| {name} | {SCENARIOS[scenario]['name']} | {mean:+.3f} | [{low:+.3f}, {high:+.3f}] |")

    lines += ["", "Cấu hình vòng trong chọn (50 fold ngoài):", ""]
    for config, count in sorted(chosen_counts.items(), key=lambda entry: -entry[1]):
        lines.append(f"- {count}× {config_name(config)}")

    lines += ["", "Per-class (nested):", "", "| Kịch bản | Bệnh | Precision | Recall | F1 |", "|---|---|---|---|---|"]
    for scenario in SCENARIOS:
        summary = nested_summary[scenario]
        for position, disease in enumerate(DISEASES):
            lines.append(f"| {SCENARIOS[scenario]['name']} | `{disease}` | {summary['precision'][0][position]:.2f} | "
                         f"{summary['recall'][0][position]:.2f} | {summary['f1'][0][position]:.2f} |")

    owner = calibrated_summary["owner"]
    baseline = reference_summaries["Mức nền (luôn parvo)"]["owner"]
    current = reference_summaries["Model web hiện tại (QĐ-18)"]["owner"]
    checks = [("accuracy > mức nền", owner["accuracy"][0] > baseline["accuracy"][0]),
              ("accuracy > model hiện tại", owner["accuracy"][0] > current["accuracy"][0]),
              ("F1 macro > mức nền", owner["f1_macro"][0] > baseline["f1_macro"][0]),
              ("F1 macro > model hiện tại", owner["f1_macro"][0] > current["f1_macro"][0]),
              ("log loss < mức nền", owner["log_loss"][0] < baseline["log_loss"][0])]
    lines += ["", "## 2. Ngưỡng nhận (định trước, kịch bản chủ nuôi, số nested đã hiệu chỉnh)", ""]
    for text, passed in checks:
        lines.append(f"- {'Đạt' if passed else '**Không đạt**'}: {text}")

    lines += ["", "## 3. Mọi hướng thử (số LẠC QUAN nếu lấy dòng cao nhất — chỉ để so hướng)", "",
              f"Cấu hình chọn trên cả 48 dòng: **{config_name(final_config)}**", ""] + SUMMARY_HEADER
    for scenario in SCENARIOS:
        lines.append(summary_row(config_name(final_config), scenario, config_summaries[final_config][scenario]))

    lines += ["", "### 3.1 Ảnh hưởng của từng hướng (trung bình F1 macro / accuracy / log loss của mọi cấu hình có hướng đó)", "",
              "| Hướng | Giá trị | " + " | ".join(f"F1 {scenario}" for scenario in SCENARIOS) +
              " | Acc owner | Log loss owner |", "|---|---|---|---|---|---|---|"]
    dimensions = [("Bộ feature / ô trống", lambda c: f"{c[0]} / {c[1]}"), ("Thuật toán", lambda c: c[2]),
                  ("Cân bằng lớp", lambda c: "có" if c[3] else "không"), ("+4 dòng đồng nghĩa", lambda c: "có" if c[4] else "không")]
    for dimension, value_of in dimensions:
        values = []
        for config in CONFIGS:
            if value_of(config) not in values:
                values.append(value_of(config))
        for value in values:
            members = [config_summaries[config] for config in CONFIGS if value_of(config) == value]
            f1_cells = [f"{np.mean([m[scenario]['f1_macro'][0] for m in members]):.3f}" for scenario in SCENARIOS]
            lines.append(f"| {dimension} | {value} | " + " | ".join(f1_cells) +
                         f" | {np.mean([m['owner']['accuracy'][0] for m in members]):.3f} | "
                         f"{np.mean([m['owner']['log_loss'][0] for m in members]):.2f} |")

    lines += ["", f"### 3.2 Toàn bộ {len(CONFIGS)} cấu hình (xếp theo F1 macro chủ nuôi)", "",
              "| Cấu hình | " + " | ".join(f"Acc {s} | F1 {s} | Log loss {s}" for s in SCENARIOS) + " |",
              "|---|" + "---|" * (3 * len(SCENARIOS))]
    for config in sorted(CONFIGS, key=lambda c: -config_summaries[c]["owner"]["f1_macro"][0]):
        cells = []
        for scenario in SCENARIOS:
            summary = config_summaries[config][scenario]
            cells += [pair(summary["accuracy"]), pair(summary["f1_macro"]), f"{summary['log_loss'][0]:.2f}"]
        lines.append(f"| {config_name(config)} | " + " | ".join(cells) + " |")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH} ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
