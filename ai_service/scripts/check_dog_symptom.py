"""Kiem tra bo sung cho train_dog_symptom.py (khong chon them cau hinh nao, khong doi nguong).

1. Quet moi to hop 1-4 trieu chung: model moi co con luon ra parvo khong
2. Nguoi dung chi chon 2 trieu chung: dong test, lay moi cap trieu chung cua dong do
3. Khoang 95% (bootstrap theo nhom dong trung) cua accuracy / F1 macro / top-2 / log loss:
   so nested da hieu chinh tru model hien tai va tru muc nen

Hai cau hinh co dinh duoc xem:
  RULE   = cau hinh quy trinh chon ra tren ca 48 dong
  SIMPLE = cung thuat toan nhung chi dung trieu chung (khong can o so nao)
So cua hai cau hinh nay la LAC QUAN (da nhin ca 48 dong); so trung thuc la nested.

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/check_dog_symptom.py   (~70 phut)
Xuat: ai_service/reports/dog_symptom_check.md (SINH TU DONG)
"""

import itertools
import sys
import time
from datetime import date

import numpy as np
from joblib import Parallel, delayed

import scenario_eval as evaluation
import train_dog_symptom as experiment
from scenario_eval import DISEASES, DOG_SOURCE, REPEAT_SEEDS, SCENARIOS, CurrentWebModel, MajorityModel

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = evaluation.AI_SERVICE_DIR / "reports" / "dog_symptom_check.md"
RULE = ("O", "mask", "nb", True, True)
SIMPLE = ("S", "median", "nb", True, True)
BOOTSTRAP_DRAWS = 2000
METRICS = ["accuracy", "f1_macro", "top2", "log_loss"]


def make_record(symptom_codes):
    return {"symptom_codes": list(symptom_codes), "age": None, "weight": None, "duration_days": None,
            "temperature": None, "heart_rate": None, "breed": None, "gender": None}


class FixedModel:
    """Cau hinh co dinh + nhiet do, du doan tren ma trieu chung."""

    def __init__(self, config, data, positions):
        self.model = experiment.fit_config(config, data, positions)
        self.temperature = experiment.select_temperature(config, data, positions)

    def scores(self, symptom_codes):
        raw = self.model.predict_scores(make_record(symptom_codes))
        return experiment.apply_temperature(raw, self.temperature)


class CurrentModel:
    def __init__(self, train_df):
        self.model = CurrentWebModel().fit(train_df)

    def scores(self, symptom_codes):
        request = evaluation.web_app.PredictRequest(species=evaluation.DOG_CODE, symptom_codes=list(symptom_codes))
        return self.model.predict_scores(request)


# ─── 1. Quet to hop ──────────────────────────────────────────────────────────

def sweep_lines(models, codes):
    combos = []
    for size in (1, 2, 3, 4):
        combos.extend(itertools.combinations(codes, size))
    lines = [f"## 1. Quét {len(combos)} tổ hợp 1–4 triệu chứng (bỏ trống mọi ô khác, train đủ 48 dòng chó)", "",
             "| Model | Ra distemper | Ra gastroenteritis | Ra kennel_cough | Ra parvo | Số bộ xác suất khác nhau | "
             "Xác suất bệnh đứng đầu (TB, lớn nhất) |", "|---|---|---|---|---|---|---|"]
    for name, model in models.items():
        counts = {disease: 0 for disease in DISEASES}
        distinct = set()
        top_values = []
        for combo in combos:
            scores = model.scores(combo)
            counts[evaluation.top_code(scores)] += 1
            distinct.add(tuple(round(scores.get(disease, 0.0), 4) for disease in DISEASES))
            top_values.append(max(scores.values()))
        cells = " | ".join(str(counts[disease]) for disease in DISEASES)
        lines.append(f"| {name} | {cells} | {len(distinct)} | {np.mean(top_values):.2f}, {np.max(top_values):.2f} |")
    return lines


# ─── 2. Chi 2 trieu chung ────────────────────────────────────────────────────

def pair_scenario_lines(data):
    dogs = data["df"][data["df"]["Animal_Type"] == DOG_SOURCE]
    results = {}
    for seed in REPEAT_SEEDS:
        for train_df, test_df in evaluation.dog_folds(data["df"], seed):
            test = [dogs.index.get_loc(index) for index in test_df.index]
            train = [position for position in range(len(dogs)) if position not in test]
            models = {"Model web hiện tại (QĐ-18)": CurrentModel(train_df),
                      "RULE (lạc quan)": FixedModel(RULE, data, train),
                      "SIMPLE (lạc quan)": FixedModel(SIMPLE, data, train)}
            cache = {name: {} for name in models}
            for position in test:
                codes = data["records"][position]["symptom_codes"]
                for symptom_pair in itertools.combinations(sorted(codes), 2):
                    for name, model in models.items():
                        if symptom_pair not in cache[name]:
                            cache[name][symptom_pair] = model.scores(symptom_pair)
                        by_seed = results.setdefault(name, {}).setdefault(seed, [])
                        by_seed.append((data["labels"][position], cache[name][symptom_pair]))
        print(f"cap trieu chung: xong seed {seed}", flush=True)
    lines = ["## 2. Chủ nuôi chỉ chọn 2 triệu chứng (mọi cặp của từng dòng test, 5-fold × 10)", "",
             "| Model | Accuracy | F1 macro | Top-2 | Log loss | Tỉ lệ ra parvo |", "|---|---|---|---|---|---|"]
    for name, by_seed in results.items():
        summary = evaluation.summarize(by_seed)
        lines.append(f"| {name} | {experiment.pair(summary['accuracy'])} | {experiment.pair(summary['f1_macro'])} | "
                     f"{summary['top2'][0]:.3f} | {summary['log_loss'][0]:.2f} | {summary['parvo_share'][0]:.2f} |")
    return lines


# ─── 3. Bootstrap so nested ──────────────────────────────────────────────────

def nested_fold(data, seed, train, test):
    """Giong run_outer cua train_dog_symptom.py nhung chi giu cau hinh duoc chon."""
    chosen = experiment.select_config(data, train, experiment.INNER_SEEDS)
    temperature = experiment.select_temperature(chosen, data, train)
    predictions = experiment.predict_positions(experiment.fit_config(chosen, data, train), data, test)
    calibrated = {}
    for scenario in SCENARIOS:
        calibrated[scenario] = [(position, true_code, experiment.apply_temperature(scores, temperature))
                                for position, true_code, scores in predictions[scenario]]
    return seed, calibrated


def scores_of_positions(by_seed, picked_positions):
    """Chi so trung binh 10 lan chia, moi lan chi lay cac dong duoc boc (co lap)."""
    per_seed = []
    for items in by_seed.values():
        by_position = {item[0]: item[1:] for item in items}
        per_seed.append(evaluation.seed_metrics([by_position[position] for position in picked_positions]))
    return {metric: np.mean([metrics[metric] for metrics in per_seed]) for metric in METRICS}


def difference(runs_a, runs_b, positions):
    a = scores_of_positions(runs_a, positions)
    b = scores_of_positions(runs_b, positions)
    return {metric: a[metric] - b[metric] for metric in METRICS}


def bootstrap_lines(data, nested, references):
    groups = np.array(data["groups"])
    unique_groups = np.unique(groups)
    rng = np.random.default_rng(0)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        picked = rng.choice(unique_groups, len(unique_groups), replace=True)
        draws.append(np.concatenate([np.flatnonzero(groups == group) for group in picked]))
    all_positions = np.arange(len(groups))

    lines = ["## 3. Chênh lệch số nested đã hiệu chỉnh − mốc, khoảng 95% (bootstrap theo nhóm dòng trùng)", "",
             "Log loss: âm = tốt hơn. Khoảng chứa 0 = chưa chắc khác nhau.", "",
             "| So với | Kịch bản | Accuracy | F1 macro | Top-2 | Log loss |", "|---|---|---|---|---|---|"]
    for name, runs in references.items():
        for scenario in SCENARIOS:
            jobs = Parallel(n_jobs=experiment.JOBS)(
                delayed(difference)(nested[scenario], runs[scenario], positions)
                for positions in [all_positions] + draws)
            cells = []
            for metric in METRICS:
                values = [job[metric] for job in jobs]
                low = np.percentile(values[1:], 2.5)
                high = np.percentile(values[1:], 97.5)
                cells.append(f"{values[0]:+.3f} [{low:+.3f}, {high:+.3f}]")
            lines.append(f"| {name} | {SCENARIOS[scenario]['name']} | " + " | ".join(cells) + " |")
            print(lines[-1], flush=True)
    return lines


def main():
    started = time.time()
    data = experiment.load_data()
    codes = sorted({code for record in data["records"] for code in record["symptom_codes"]})
    all_positions = list(range(len(data["records"])))

    sweep = sweep_lines({"Model web hiện tại (QĐ-18)": CurrentModel(data["df"]),
                         f"RULE = {experiment.config_name(RULE)}": FixedModel(RULE, data, all_positions),
                         f"SIMPLE = {experiment.config_name(SIMPLE)}": FixedModel(SIMPLE, data, all_positions)}, codes)
    print("\n".join(sweep), flush=True)
    pairs = pair_scenario_lines(data)
    print("\n".join(pairs), flush=True)

    references = {"Mức nền (luôn parvo)": experiment.run_reference(data, MajorityModel),
                  "Model web hiện tại (QĐ-18)": experiment.run_reference(data, CurrentWebModel)}
    outputs = Parallel(n_jobs=experiment.JOBS, verbose=5)(
        delayed(nested_fold)(data, seed, train, test) for seed, train, test in experiment.outer_splits(data))
    nested = experiment.empty_runs()
    for seed, calibrated in outputs:
        for scenario in SCENARIOS:
            nested[scenario][seed].extend(calibrated[scenario])

    lines = ["# Kiểm tra bổ sung model cờ triệu chứng", "",
             "> ⚠️ **File này sinh tự động bởi `ai_service/scripts/check_dog_symptom.py`. Đừng sửa tay.**", "",
             f"**Ngày chạy:** {date.today()}. Số của RULE / SIMPLE là số lạc quan (cấu hình đã chọn khi nhìn cả 48 dòng).", ""]
    lines += sweep + [""] + pairs + [""] + bootstrap_lines(data, nested, references)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH} ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
