"""Khung danh gia theo KICH BAN NHAP LIEU THAT cua trang web (chi cho, dong chua train).

train_no_other.py do tren dong test co DU chi so (nhiet do, nhip tim...). Trang chu nuoi khong co
cac o do, nen so 0.620 khong phan anh cai nguoi dung nhan duoc. Module nay do them hai kich ban thieu o.

Cach chia: StratifiedGroupKFold 5 phan x 10 lan tren cac dong CHO; dong cua loai khac luon nam trong
tap train (giong app.py train tren moi loai). Nhom = cac dong trung het feature, vi du lieu co vai dong
cho lap y het - de roi vao ca train lan test la ro ri.

Moi model ung vien la mot lop co:
  fit(train_df)                -> hoc tren tap train (tu tang cuong neu can, chi thay tap train)
  predict_scores(request)      -> dict ma benh -> xac suat, tong = 1
"request" la PredictRequest cua app.py, dung y nhu trang web gui len.

Chi de import, khong chay truc tiep.
"""

import functools
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE_DIR))

import app as web_app  # noqa: E402
import kaggle_pipeline  # noqa: E402
from kaggle_pipeline import (  # noqa: E402
    NOTEBOOK_XGB_PARAMS,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    build_yes_no_column_by_text,
    disease_code_of,
    load_without_other,
    predict_disease_scores,
)
from load_cleaned_animal import load_mapping, load_symptoms_json  # noqa: E402

# categorize_weight goi pd.cut cho tung dong nen rat cham; nho ket qua khong doi gia tri tra ve
kaggle_pipeline.categorize_weight = functools.lru_cache(maxsize=None)(kaggle_pipeline.categorize_weight)

DOG_SOURCE = "Dog"
DOG_CODE = "DOG"
DISEASES = ["distemper", "gastroenteritis", "kennel_cough", "parvo"]

FOLD_COUNT = 5
REPEAT_SEEDS = list(range(10))   # 0..9 lien tiep, dinh truoc khi thay ket qua
RANDOM_STATE = 42

# Kich ban -> cac o duoc nhap (trieu chung luon co)
SCENARIOS = {
    "full": {"name": "Đủ chỉ số (trang bác sĩ)",
             "fields": ["breed", "gender", "age", "weight", "temperature", "heart_rate", "duration_days"]},
    "owner": {"name": "Trang chủ nuôi (không nhiệt độ, nhịp tim)",
              "fields": ["breed", "gender", "age", "weight", "duration_days"]},
    "symptoms": {"name": "Chỉ triệu chứng", "fields": []},
}

SYMPTOM_MAP, _, DISEASE_MAP = load_mapping()
GENDER_CODE = {"Male": "MALE", "Female": "FEMALE"}


# ─── Du lieu ─────────────────────────────────────────────────────────────────

def load_rows():
    """132 dong cua QD-18 (bo "Other")."""
    return load_without_other()


def dog_code(row):
    return disease_code_of(DOG_SOURCE, row[TARGET_COLUMN], DISEASE_MAP)


def symptom_codes_of(row):
    """Ma trieu chung cua mot dong, bo chuoi khong co trong mapping va bo trung."""
    codes = []
    for column in SYMPTOM_COLUMNS:
        code = SYMPTOM_MAP.get(row[column])
        if code is not None and code not in codes:
            codes.append(code)
    return codes


def build_request(row, scenario):
    """Request dung nhu trang web gui cho kich ban nay."""
    values = {
        "breed": row["Breed"],
        "gender": GENDER_CODE.get(row["Gender"]),
        "age": float(row["Age"]),
        "weight": float(row["Weight"]),
        "temperature": float(row["Body_Temperature"]),
        "heart_rate": float(row["Heart_Rate"]),
        "duration_days": float(row["Duration_Num"]),
    }
    request_fields = {}
    for field in SCENARIOS[scenario]["fields"]:
        request_fields[field] = values[field]
    return web_app.PredictRequest(species=DOG_CODE, symptom_codes=symptom_codes_of(row), **request_fields)


def duplicate_groups(df):
    """So nhom cho tung dong: cac dong giong het moi cot (tru nhan) vao cung mot nhom."""
    group_by_key = {}
    groups = []
    feature_columns = [column for column in df.columns if column != TARGET_COLUMN]
    for _, row in df.iterrows():
        key = tuple(str(row[column]) for column in feature_columns)
        if key not in group_by_key:
            group_by_key[key] = len(group_by_key)
        groups.append(group_by_key[key])
    return groups


def dog_folds(df, seed):
    """Sinh (train_df, test_df): test chi gom cho, train gom cho con lai + moi loai khac."""
    dogs = df[df["Animal_Type"] == DOG_SOURCE]
    others = df[df["Animal_Type"] != DOG_SOURCE]
    splitter = StratifiedGroupKFold(n_splits=FOLD_COUNT, shuffle=True, random_state=seed)
    for train_positions, test_positions in splitter.split(dogs, dogs[TARGET_COLUMN], duplicate_groups(dogs)):
        # sort_index giu thu tu dong goc nhu app.py doc tu CSV
        train_index = list(dogs.index[train_positions]) + list(others.index)
        yield df.loc[sorted(train_index)], dogs.iloc[test_positions]


# ─── Model hien tai, chay qua dung code cua app.py ───────────────────────────

class CurrentWebModel:
    """Model QD-18. Muon _build_rows cua app.py thay vi viet lai, de khong lech voi service that.

    Tham so chi de lam ablation (chan doan nguyen nhan):
      default_duration: so ngay dien khi bo trong; None = trung vi cua cho
      pipeline_class: lop xu ly feature; mac dinh NotebookFeaturePipeline (giong app.py)
    """

    def __init__(self, default_duration=web_app.DEFAULT_DURATION_DAYS, pipeline_class=NotebookFeaturePipeline):
        self.default_duration = default_duration
        self.pipeline_class = pipeline_class

    def fit(self, train_df):
        augmented = augment_training_rows(train_df, RANDOM_STATE, add_noise=False)
        X_train = augmented.drop(columns=[TARGET_COLUMN])
        label_encoder = LabelEncoder()
        y_train = label_encoder.fit_transform(augmented[TARGET_COLUMN])
        self.class_labels = list(label_encoder.classes_)

        self.pipeline = self.pipeline_class().fit(X_train, y_train, category_source=X_train)
        self.model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **NOTEBOOK_XGB_PARAMS)
        self.model.fit(self.pipeline.transform(X_train), y_train)
        self._load_web_state(train_df)
        return self

    def _load_web_state(self, train_df):
        """Dung lai bien toan cuc cua app.py tu tap train (khong nhin tap test)."""
        web_app._symptoms_data = load_symptoms_json()
        web_app._disease_map = DISEASE_MAP
        web_app._yes_no_column_by_text = build_yes_no_column_by_text()
        web_app._class_labels = self.class_labels
        web_app._symptom_text_by_code = web_app._build_symptom_text_by_code(train_df, SYMPTOM_MAP)
        web_app._duration_text_by_days = web_app._build_duration_text_by_days(train_df)
        self.profile = web_app._build_species_profiles(train_df, SYMPTOM_MAP)[DOG_CODE]
        if self.default_duration is None:
            dog_rows = train_df[train_df["Animal_Type"] == DOG_SOURCE]
            self.profile["defaults"]["duration_days"] = float(dog_rows["Duration_Num"].median())
        else:
            self.profile["defaults"]["duration_days"] = float(self.default_duration)

    def predict_scores(self, request):
        # Trieu chung chi co trong dong test (vd. skin_lesion co dung 1 dong): model khong co cot nao cho no
        known_codes = []
        for code in request.symptom_codes:
            if code in web_app._symptom_text_by_code:
                known_codes.append(code)
        rows, weights, _ = web_app._build_rows(request, self.profile, known_codes)
        return predict_disease_scores(self.model, self.pipeline, rows, weights, self.class_labels,
                                      DOG_SOURCE, DISEASE_MAP)


class MajorityModel:
    """Muc nen: luon doan benh cho pho bien nhat trong tap train."""

    def fit(self, train_df):
        counts = {}
        for _, row in train_df[train_df["Animal_Type"] == DOG_SOURCE].iterrows():
            code = dog_code(row)
            counts[code] = counts.get(code, 0) + 1
        self.scores = {}
        total = sum(counts.values())
        for code in DISEASES:
            self.scores[code] = counts.get(code, 0) / total
        return self

    def predict_scores(self, request):
        return dict(self.scores)


# ─── Chay CV va tinh chi so ──────────────────────────────────────────────────

def run_cv(df, make_model, seeds=REPEAT_SEEDS):
    """results[scenario][seed] = danh sach (nhan that, dict xac suat) cua 48 dong cho, moi dong test 1 lan."""
    results = {}
    for scenario in SCENARIOS:
        results[scenario] = {}
        for seed in seeds:
            results[scenario][seed] = []

    for seed in seeds:
        for train_df, test_df in dog_folds(df, seed):
            model = make_model().fit(train_df)
            for _, row in test_df.iterrows():
                for scenario in SCENARIOS:
                    scores = model.predict_scores(build_request(row, scenario))
                    results[scenario][seed].append((dog_code(row), scores))
    return results


def top_code(scores):
    """Benh xac suat cao nhat; hoa thi lay ma dung truoc theo bang chu cai cho on dinh."""
    best_code = None
    for code in sorted(scores):
        if best_code is None or scores[code] > scores[best_code]:
            best_code = code
    return best_code


def seed_metrics(items):
    true_codes = []
    predicted_codes = []
    log_losses = []
    top2_hits = 0
    for true_code, scores in items:
        true_codes.append(true_code)
        predicted_codes.append(top_code(scores))
        log_losses.append(-np.log(max(scores.get(true_code, 0.0), 1e-6)))
        ranked = sorted(scores, key=scores.get, reverse=True)
        if true_code in ranked[:2]:
            top2_hits += 1
    precision, recall, f1, _ = precision_recall_fscore_support(
        true_codes, predicted_codes, labels=DISEASES, average=None, zero_division=0)
    return {
        "accuracy": accuracy_score(true_codes, predicted_codes),
        "top2": top2_hits / len(items),
        "precision_macro": float(np.mean(precision)),
        "recall_macro": float(np.mean(recall)),
        "f1_macro": float(np.mean(f1)),
        "log_loss": float(np.mean(log_losses)),
        "parvo_share": predicted_codes.count("parvo") / len(items),
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def summarize(results_by_seed):
    """Trung binh va do lech chuan giua cac lan chia."""
    per_seed = [seed_metrics(items) for items in results_by_seed.values()]
    summary = {}
    for metric in per_seed[0]:
        values = np.array([metrics[metric] for metrics in per_seed])
        summary[metric] = (values.mean(axis=0), values.std(axis=0))
    return summary
