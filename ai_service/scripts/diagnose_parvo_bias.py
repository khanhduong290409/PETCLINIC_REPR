"""Chan doan vi sao model web (QD-18) luon ra Parvo khi chi nhap trieu chung. CHI DO, khong sua model.

  1. Tai hien: moi to hop 1-4 trieu chung + 48 dong cho qua 3 kich ban
  2. Feature nao lot qua SelectKBest, importance, trieu chung cho nao model nhin thay duoc
  3. Lech giua train va luc dung: cot Yes/No, so ngay = 1, cac o trung vi
  4. Ablation tren dong chua train (StratifiedGroupKFold 5 x 10, xem scenario_eval.py)
  5. Tran ly thuyet: rieng bo trieu chung tach duoc benh den dau

Chay: ai_service/.venv/Scripts/python.exe ai_service/scripts/diagnose_parvo_bias.py
Xuat: ai_service/reports/parvo_bias_diagnosis.md (SINH TU DONG)
"""

import itertools
import sys
from datetime import date

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

import scenario_eval as evaluation
from kaggle_pipeline import (
    NOTEBOOK_XGB_PARAMS,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    build_yes_no_column_by_text,
)
from scenario_eval import (
    DISEASES,
    DOG_CODE,
    DOG_SOURCE,
    RANDOM_STATE,
    SCENARIOS,
    CurrentWebModel,
    MajorityModel,
    web_app,
)

sys.stdout.reconfigure(encoding="utf-8")

REPORT_PATH = evaluation.AI_SERVICE_DIR / "reports" / "parvo_bias_diagnosis.md"
NUMERIC_FIELDS = ["age", "weight", "temperature", "heart_rate", "duration_days"]


# ─── Bien the model chi de ablation ──────────────────────────────────────────

class DogSelectorModel(CurrentWebModel):
    """Nhu model web, nhung SelectKBest chon 20 feature CHI tu dong cho (XGBoost van train moi loai)."""

    def fit(self, train_df):
        augmented = augment_training_rows(train_df, RANDOM_STATE, add_noise=False)
        X_train = augmented.drop(columns=[TARGET_COLUMN])
        label_encoder = LabelEncoder()
        y_train = label_encoder.fit_transform(augmented[TARGET_COLUMN])
        self.class_labels = list(label_encoder.classes_)

        is_dog = (augmented["Animal_Type"] == DOG_SOURCE).to_numpy()
        self.pipeline = NotebookFeaturePipeline().fit(X_train[is_dog], y_train[is_dog], category_source=X_train)
        self.model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **NOTEBOOK_XGB_PARAMS)
        self.model.fit(self.pipeline.transform(X_train), y_train)
        self._load_web_state(train_df)
        return self


class DogOnlyModel(CurrentWebModel):
    """Nhu model web, nhung bo het dong loai khac khi train."""

    def fit(self, train_df):
        return super().fit(train_df[train_df["Animal_Type"] == DOG_SOURCE].reset_index(drop=True))


# ─── Phan 1: tai hien ────────────────────────────────────────────────────────

def symptom_combo_stats(model):
    codes = sorted(model.profile["symptom_codes"])
    stats = []
    for size in range(1, web_app.MAX_SYMPTOMS + 1):
        parvo_count = 0
        score_vectors = set()
        top_scores = []
        combos = list(itertools.combinations(codes, size))
        for combo in combos:
            scores = model.predict_scores(web_app.PredictRequest(species=DOG_CODE, symptom_codes=list(combo)))
            if evaluation.top_code(scores) == "parvo":
                parvo_count += 1
            score_vectors.add(tuple(round(scores[code], 4) for code in DISEASES))
            top_scores.append(max(scores.values()))
        stats.append({"size": size, "count": len(combos), "parvo": parvo_count,
                      "vectors": len(score_vectors), "min": min(top_scores), "max": max(top_scores)})
    return stats


def training_row_stats(model, dogs):
    """Tren chinh 48 dong da train - KHONG phai diem tong quat, chi de so voi so do ngay 2026-11-21."""
    stats = {}
    for scenario in SCENARIOS:
        correct = 0
        parvo = 0
        for _, row in dogs.iterrows():
            predicted = evaluation.top_code(model.predict_scores(evaluation.build_request(row, scenario)))
            if predicted == evaluation.dog_code(row):
                correct += 1
            if predicted == "parvo":
                parvo += 1
        stats[scenario] = {"accuracy": correct / len(dogs), "parvo": parvo}
    return stats


# ─── Phan 2: feature ─────────────────────────────────────────────────────────

def selected_feature_table(model):
    columns = model.pipeline.selected_columns()
    pairs = list(zip(columns, model.model.feature_importances_))
    pairs.sort(key=lambda pair: -pair[1])
    return pairs


def symptom_visibility(model):
    """Moi trieu chung cua cho -> cac feature duoc chon co the doi gia tri khi chon trieu chung do."""
    selected = model.pipeline.selected_columns()
    yes_no_by_text = build_yes_no_column_by_text()
    visibility = {}
    for code in sorted(model.profile["symptom_codes"]):
        text = web_app._symptom_text_by_code[code]
        seen = []
        for column in SYMPTOM_COLUMNS:
            if f"{column}_{text}" in selected:
                seen.append(f"{column}_{text}")
        if yes_no_by_text.get(text) in selected:
            seen.append(yes_no_by_text[text])
        visibility[code] = seen
    return visibility


# ─── Phan 3: lech giua train va luc dung ─────────────────────────────────────

def yes_no_agreement(dogs):
    """Cot Yes/No trong CSV co khop voi 4 cot chu khong (app suy Yes/No tu cot chu)."""
    yes_no_by_text = build_yes_no_column_by_text()
    rows = []
    for column in sorted(set(yes_no_by_text.values())):
        mentioned_yes = mentioned = absent_yes = absent = 0
        for _, row in dogs.iterrows():
            is_mentioned = False
            for symptom_column in SYMPTOM_COLUMNS:
                if yes_no_by_text.get(row[symptom_column]) == column:
                    is_mentioned = True
            if is_mentioned:
                mentioned += 1
                mentioned_yes += row[column]
            else:
                absent += 1
                absent_yes += row[column]
        rows.append({"column": column, "mentioned": mentioned, "mentioned_yes": mentioned_yes,
                     "absent": absent, "absent_yes": absent_yes})
    return rows


def duration_sweep(model):
    """Chi nhap trieu chung, doi so ngay dien tu dong: ty le ra parvo tren 231 to hop 1-3 trieu chung."""
    codes = sorted(model.profile["symptom_codes"])
    combos = []
    for size in (1, 2, 3):
        combos.extend(itertools.combinations(codes, size))
    result = []
    for days in range(1, 8):
        counts = {code: 0 for code in DISEASES}
        for combo in combos:
            request = web_app.PredictRequest(species=DOG_CODE, symptom_codes=list(combo), duration_days=days)
            counts[evaluation.top_code(model.predict_scores(request))] += 1
        result.append((days, counts))
    return result


def median_profile_sweep(model, dogs):
    """Giu nguyen trieu chung cua tung dong, thay 5 o so bang trung vi cua TUNG benh: model ra gi."""
    sources = {"age": "Age", "weight": "Weight", "temperature": "Body_Temperature",
               "heart_rate": "Heart_Rate", "duration_days": "Duration_Num"}
    dog_codes = dogs.apply(evaluation.dog_code, axis=1)
    result = []
    for disease in DISEASES:
        medians = {}
        for field, column in sources.items():
            medians[field] = float(dogs.loc[dog_codes == disease, column].median())
        counts = {code: 0 for code in DISEASES}
        for _, row in dogs.iterrows():
            request = web_app.PredictRequest(species=DOG_CODE, symptom_codes=evaluation.symptom_codes_of(row), **medians)
            counts[evaluation.top_code(model.predict_scores(request))] += 1
        result.append((disease, medians, counts))
    return result


def duplicate_leak(df):
    """So dong test cho co ban sao y het trong tap train, o dung cach chia cua train_no_other.py."""
    groups = np.array(evaluation.duplicate_groups(df))
    counts = []
    for seed in [42, 0, 1, 2, 3]:
        train_df, test_df = train_test_split(df, test_size=0.2, random_state=seed, stratify=df[TARGET_COLUMN])
        train_groups = set(groups[train_df.index])
        leaked = 0
        for index in test_df.index:
            if df.loc[index, "Animal_Type"] == DOG_SOURCE and groups[index] in train_groups:
                leaked += 1
        counts.append((seed, leaked))
    return counts


# ─── Phan 4: ablation tren dong chua train ───────────────────────────────────

def request_without(request, fields):
    values = request.model_dump()
    for field in fields:
        values[field] = None
    return web_app.PredictRequest(**values)


def field_ablation(df):
    """Model web, dong chua train: bo tung o, va thay trieu chung cua dong bang mot trieu chung co dinh."""
    variants = {
        "Đủ ô": [],
        "Bỏ tuổi": ["age"],
        "Bỏ cân nặng": ["weight"],
        "Bỏ nhiệt độ": ["temperature"],
        "Bỏ nhịp tim": ["heart_rate"],
        "Bỏ số ngày": ["duration_days"],
        "Bỏ giống": ["breed"],
        "Bỏ giới tính": ["gender"],
        "Bỏ cả 5 ô số": NUMERIC_FIELDS,
    }
    per_seed = {name: [] for name in variants}
    per_seed["Giữ ô số, thay triệu chứng bằng 1 triệu chứng cố định (sốt)"] = []
    for seed in evaluation.REPEAT_SEEDS:
        items = {name: [] for name in per_seed}
        for train_df, test_df in evaluation.dog_folds(df, seed):
            model = CurrentWebModel().fit(train_df)
            for _, row in test_df.iterrows():
                request = evaluation.build_request(row, "full")
                true_code = evaluation.dog_code(row)
                for name, fields in variants.items():
                    items[name].append((true_code, model.predict_scores(request_without(request, fields))))
                values = request.model_dump()
                values["symptom_codes"] = ["fever"]
                fixed_request = web_app.PredictRequest(**values)
                items["Giữ ô số, thay triệu chứng bằng 1 triệu chứng cố định (sốt)"].append(
                    (true_code, model.predict_scores(fixed_request)))
        for name in items:
            per_seed[name].append(evaluation.seed_metrics(items[name]))
        print(f"  ablation o nhap, seed {seed} xong")
    return per_seed


def model_ablation(df):
    models = {
        "Mức nền (luôn parvo)": MajorityModel,
        "Model web hiện tại": CurrentWebModel,
        "Số ngày mặc định = trung vị của chó": lambda: CurrentWebModel(default_duration=None),
        "SelectKBest chỉ fit trên chó": DogSelectorModel,
        "Chỉ train trên chó": DogOnlyModel,
    }
    results = {}
    for name, make_model in models.items():
        runs = evaluation.run_cv(df, make_model)
        results[name] = {scenario: evaluation.summarize(runs[scenario]) for scenario in SCENARIOS}
        print(f"  {name}: " + " | ".join(
            f"{scenario} {results[name][scenario]['accuracy'][0]:.3f}" for scenario in SCENARIOS))
    return results


# ─── Phan 5: tran ly thuyet ──────────────────────────────────────────────────

def symptom_ceiling(dogs):
    """Neu chi biet BO trieu chung: doan dung nhieu nhat duoc bao nhieu dong (biet truoc dap an -> tran tren)."""
    groups = {}
    for _, row in dogs.iterrows():
        key = tuple(sorted(evaluation.symptom_codes_of(row)))
        if key not in groups:
            groups[key] = []
        groups[key].append(evaluation.dog_code(row))
    best = 0
    ambiguous_rows = 0
    for codes in groups.values():
        best += max(codes.count(code) for code in set(codes))
        if len(set(codes)) > 1:
            ambiguous_rows += len(codes)
    return {"sets": len(groups), "ceiling": best / len(dogs), "ambiguous": ambiguous_rows, "groups": groups}


# ─── Bao cao ─────────────────────────────────────────────────────────────────

def pair(values):
    return f"{values[0]:.3f} ± {values[1]:.3f}"


def main():
    df = evaluation.load_rows()
    dogs = df[df["Animal_Type"] == DOG_SOURCE]
    model = CurrentWebModel().fit(df)
    defaults = dict(model.profile["defaults"])

    lines = ["# Vì sao model web (QĐ-18) luôn ra Parvo — số đo", "",
             "> ⚠️ **File này sinh tự động bởi `ai_service/scripts/diagnose_parvo_bias.py`. Đừng sửa tay.**", "",
             f"**Ngày chạy:** {date.today()} · Model: đúng cấu hình `app.py`, dự đoán qua code của `app.py`.", ""]

    lines += ["## 1. Tái hiện", "", f"Chỉ nhập triệu chứng (giá trị tự điền: `{defaults}`), model train trên cả 132 dòng:", "",
              "| Số triệu chứng | Số tổ hợp | Ra parvo | Số bộ xác suất khác nhau | Xác suất top-1 |", "|---|---|---|---|---|"]
    for item in symptom_combo_stats(model):
        lines.append(f"| {item['size']} | {item['count']} | {item['parvo']} | **{item['vectors']}** | "
                     f"{item['min']:.3f}–{item['max']:.3f} |")
    lines += ["", "48 dòng chó **đã train** (không phải điểm tổng quát):", "",
              "| Kịch bản | Đúng | Ra parvo |", "|---|---|---|"]
    for scenario, item in training_row_stats(model, dogs).items():
        lines.append(f"| {SCENARIOS[scenario]['name']} | {item['accuracy']:.3f} | {item['parvo']}/48 |")
    print("Phan 1 xong")

    lines += ["", "## 2. Model nhìn thấy gì", "", "20 feature SelectKBest chọn (fit trên 132 dòng × 24 hoán vị, mọi loài, 12 nhãn):", "",
              "| Feature | Importance |", "|---|---|"]
    for column, importance in selected_feature_table(model):
        lines.append(f"| `{column}` | {importance:.3f} |")
    lines += ["", "| Triệu chứng chọn được trên web | Feature đổi theo triệu chứng đó |", "|---|---|"]
    for code, seen in symptom_visibility(model).items():
        shown = ", ".join(f"`{column}`" for column in seen) if seen else "**không có** — chọn vào không đổi kết quả"
        lines.append(f"| `{code}` | {shown} |")

    lines += ["", "## 3. Lệch giữa dữ liệu train và lúc dùng", "",
              "**Cột Yes/No trên 48 dòng chó** (train dùng cột trong CSV, lúc dự đoán app suy từ triệu chứng đã chọn):", "",
              "| Cột | Cột chữ có ghi → CSV = Yes | Cột chữ không ghi → CSV = Yes |", "|---|---|---|"]
    for item in yes_no_agreement(dogs):
        lines.append(f"| `{item['column']}` | {item['mentioned_yes']}/{item['mentioned']} | "
                     f"{item['absent_yes']}/{item['absent']} |")
    duration_counts = dogs["Duration_Num"].value_counts().sort_index()
    duration_text = ", ".join(f"{int(days)} ngày: {count}" for days, count in duration_counts.items())
    lines += ["", f"**Số ngày bệnh trong 48 dòng chó:** {duration_text}.", "",
              "Đổi số ngày tự điền (231 tổ hợp 1–3 triệu chứng):", "",
              "| Số ngày | " + " | ".join(DISEASES) + " |", "|---|" + "---|" * len(DISEASES)]
    for days, counts in duration_sweep(model):
        lines.append(f"| {days} | " + " | ".join(str(counts[code]) for code in DISEASES) + " |")
    lines += ["", "Giữ triệu chứng của 48 dòng, thay 5 ô số bằng trung vị của từng bệnh:", "",
              "| Dùng trung vị của | Giá trị (tuổi, cân, nhiệt, tim, ngày) | " + " | ".join(DISEASES) + " |",
              "|---|---|" + "---|" * len(DISEASES)]
    for disease, medians, counts in median_profile_sweep(model, dogs):
        lines.append(f"| {disease} | {list(medians.values())} | " + " | ".join(str(counts[code]) for code in DISEASES) + " |")
    lines += ["", "**Dòng trùng hệt:** số dòng test chó có bản sao trong tập train ở cách chia của `train_no_other.py`: "
              + ", ".join(f"seed {seed}: {leaked}" for seed, leaked in duplicate_leak(df)) + ".", ""]
    print("Phan 2-3 xong")

    lines += ["## 4. Ablation trên dòng chưa train (5-fold gom nhóm dòng trùng × 10 lần)", "",
              "### 4.1 Bỏ từng ô nhập (model web hiện tại, kịch bản đủ chỉ số)", "",
              "| Biến thể | Accuracy | F1 macro | Tỉ lệ ra parvo |", "|---|---|---|---|"]
    for name, metrics in field_ablation(df).items():
        accuracy = np.array([item["accuracy"] for item in metrics])
        f1 = np.array([item["f1_macro"] for item in metrics])
        parvo = np.array([item["parvo_share"] for item in metrics])
        lines.append(f"| {name} | {accuracy.mean():.3f} ± {accuracy.std():.3f} | {f1.mean():.3f} ± {f1.std():.3f} | "
                     f"{parvo.mean():.2f} |")

    results = model_ablation(df)
    lines += ["", "### 4.2 Đổi cách train, cả ba kịch bản", "",
              "| Model | Kịch bản | Accuracy | Precision macro | Recall macro | F1 macro | Top-2 | Log loss | Tỉ lệ ra parvo |",
              "|---|---|---|---|---|---|---|---|---|"]
    for name, by_scenario in results.items():
        for scenario, summary in by_scenario.items():
            lines.append(f"| {name} | {SCENARIOS[scenario]['name']} | {pair(summary['accuracy'])} | "
                         f"{pair(summary['precision_macro'])} | {pair(summary['recall_macro'])} | "
                         f"{pair(summary['f1_macro'])} | {summary['top2'][0]:.3f} | {summary['log_loss'][0]:.2f} | "
                         f"{summary['parvo_share'][0]:.2f} |")

    lines += ["", "Per-class của model web hiện tại (trung bình 10 lần chia):", "",
              "| Kịch bản | Bệnh | Precision | Recall | F1 |", "|---|---|---|---|---|"]
    for scenario, summary in results["Model web hiện tại"].items():
        for position, disease in enumerate(DISEASES):
            lines.append(f"| {SCENARIOS[scenario]['name']} | `{disease}` | {summary['precision'][0][position]:.2f} | "
                         f"{summary['recall'][0][position]:.2f} | {summary['f1'][0][position]:.2f} |")

    ceiling = symptom_ceiling(dogs)
    lines += ["", "## 5. Trần của riêng bộ triệu chứng", "",
              f"48 dòng có **{ceiling['sets']}** bộ triệu chứng khác nhau; {ceiling['ambiguous']} dòng nằm trong bộ trùng với bệnh khác. "
              f"Biết trước đáp án và luôn đoán bệnh nhiều nhất của bộ đó cũng chỉ đúng **{ceiling['ceiling']:.3f}** "
              "(chặn trên lạc quan: bộ chỉ có 1 dòng được tính là đúng).", "",
              "| Bộ triệu chứng (≥ 2 dòng) | " + " | ".join(DISEASES) + " |", "|---|" + "---|" * len(DISEASES)]
    for key, codes in sorted(ceiling["groups"].items(), key=lambda entry: -len(entry[1])):
        if len(codes) >= 2:
            lines.append(f"| {', '.join(key)} | " + " | ".join(str(codes.count(code)) for code in DISEASES) + " |")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Da ghi {REPORT_PATH}")


if __name__ == "__main__":
    main()
