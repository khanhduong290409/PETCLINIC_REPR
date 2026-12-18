"""FastAPI micro-service chẩn đoán bệnh thú y — XGBoost, bỏ "Other", chỉ chẩn đoán cho chó (QĐ-18).

Các bước xử lý và tham số XGBoost giữ như notebook Kaggle (QĐ-17), nhưng các bệnh chiếm < 2%
dữ liệu bị BỎ HẲN thay vì gộp thành "Other" → 132 dòng / 12 nhãn. Model train trên cả 132 dòng
(mọi loài), tập train được tăng cường bằng hoán vị triệu chứng; web chỉ chẩn đoán cho chó.
Hiệu năng báo cáo bằng split 80/20 nhiều seed trong reports/no_other_metrics.md, nên ở đây
không giữ tập test.

Xử lý dữ liệu và cách dự đoán dùng chung scripts/kaggle_pipeline.py với script đánh giá —
hai nơi lệch nhau một cột là model đoán sai mà không báo lỗi.

Model 44 bệnh (QĐ-16) giữ ở app_ca44.py để so sánh. Model 12 bệnh + "Other" (QĐ-17) chỉ còn
script đánh giá train_kaggle_replica.py.

Service chỉ được Spring Boot gọi (AiController), nên không cấu hình CORS.

Chạy: uvicorn app:app --port 8001 --reload
Hoặc: python -m uvicorn app:app --port 8001
"""

import statistics
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

# Module xử lý dữ liệu nằm trong scripts/ để script đánh giá import trực tiếp được
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from kaggle_pipeline import (  # noqa: E402
    NOTEBOOK_XGB_PARAMS,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    NotebookFeaturePipeline,
    augment_training_rows,
    build_symptom_order_rows,
    build_yes_no_column_by_text,
    load_without_other,
    predict_disease_scores,
    supported_species_sources,
)
from load_cleaned_animal import load_mapping, load_symptoms_json  # noqa: E402

RANDOM_STATE = 42
MODEL_NAME = "XGBoost"

# Tăng cường tập train bằng hoán vị triệu chứng: accuracy trên chó cao nhất và ổn định nhất
# trong 3 cấu hình (reports/no_other_metrics.md mục 3). Không cộng nhiễu số.
USE_SYMPTOM_PERMUTATION = True

# Web chỉ chẩn đoán cho chó (QĐ-18): phòng khám chủ yếu khám chó, mèo không có dữ liệu
WEB_SPECIES = {"DOG"}

# Ô "số ngày có triệu chứng" để trống -> mặc định 1 ngày (không dùng trung vị như các ô khác)
DEFAULT_DURATION_DAYS = 1

# Notebook có đúng 4 ô Symptom_1..4
MAX_SYMPTOMS = len(SYMPTOM_COLUMNS)

# Ô số của request -> cột trong CSV (sau add_derived_columns) để tính trung vị theo loài
NUMERIC_SOURCE_COLUMN = {
    "age": "Age",
    "weight": "Weight",
    "temperature": "Body_Temperature",
    "heart_rate": "Heart_Rate",
    "duration_days": "Duration_Num",
}

# Tên tiếng Việt của các ô số, dùng trong thông báo "đã tự điền"
NUMERIC_FIELD_VI = {
    "age": "tuổi",
    "weight": "cân nặng",
    "temperature": "nhiệt độ",
    "heart_rate": "nhịp tim",
    "duration_days": f"số ngày bệnh (mặc định {DEFAULT_DURATION_DAYS} ngày)",
}

# Request gửi "MALE"/"FEMALE", CSV ghi "Male"/"Female"
GENDER_SOURCE = {"MALE": "Male", "FEMALE": "Female"}

# ─── Trạng thái toàn cục, dựng một lần lúc khởi động ─────────────────────────
_model: Optional[XGBClassifier] = None
_pipeline: Optional[NotebookFeaturePipeline] = None
_class_labels: list[str] = []
_disease_map: dict[str, str] = {}            # "Dog|Parvovirus" -> "parvo"
_yes_no_column_by_text: dict[str, str] = {}  # "Appetite Loss" -> "Appetite_Loss"
_symptom_text_by_code: dict[str, str] = {}   # "anorexia" -> "Appetite Loss"
_duration_text_by_days: dict[int, str] = {}  # 7 -> "7 days"
_symptoms_data: dict = {}
_disease_species: dict[str, str] = {}        # mã bệnh -> mã loài
_species_profiles: dict[str, dict] = {}      # mã loài -> thống kê lấy từ dữ liệu train


def _count_values(values) -> dict:
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def _most_frequent(counts: dict):
    """Giá trị xuất hiện nhiều nhất; hòa thì lấy giá trị nhỏ nhất theo thứ tự sắp xếp cho ổn định."""
    best_value = None
    best_count = -1
    for value in sorted(counts):
        if counts[value] > best_count:
            best_value = value
            best_count = counts[value]
    return best_value


def _build_symptom_text_by_code(df, symptom_map: dict) -> dict[str, str]:
    """Mã triệu chứng -> cách viết phổ biến nhất trong 4 cột chữ.

    Notebook one-hot nguyên chuỗi nên "Appetite Loss" và "Loss of Appetite" là hai cột khác nhau;
    chọn cách viết model gặp nhiều nhất khi điền vào ô Symptom_x.
    """
    text_counts_by_code: dict[str, dict] = {}
    for column in SYMPTOM_COLUMNS:
        for text in df[column]:
            code = symptom_map.get(text)
            if code is None:
                continue
            if code not in text_counts_by_code:
                text_counts_by_code[code] = {}
            text_counts_by_code[code][text] = text_counts_by_code[code].get(text, 0) + 1

    result = {}
    for code, text_counts in text_counts_by_code.items():
        result[code] = _most_frequent(text_counts)
    return result


def _build_duration_text_by_days(df) -> dict[int, str]:
    """Số ngày -> chuỗi Duration phổ biến nhất có cùng số ngày (vd. 7 -> "7 days", không phải "1 week")."""
    text_counts_by_days: dict[int, dict] = {}
    for text, days in zip(df["Duration"], df["Duration_Num"]):
        days = int(days)
        if days not in text_counts_by_days:
            text_counts_by_days[days] = {}
        text_counts_by_days[days][text] = text_counts_by_days[days].get(text, 0) + 1

    result = {}
    for days, text_counts in text_counts_by_days.items():
        result[days] = _most_frequent(text_counts)
    return result


def _build_species_profiles(df, symptom_map: dict) -> dict[str, dict]:
    """Thống kê theo loài (chỉ loài hiện trên web): triệu chứng, giống, giới tính, giá trị mặc định, bệnh.

    Dùng để (1) điền giá trị thiếu khi dự đoán và (2) trả về cho frontend,
    chỉ hiện những triệu chứng/giống thực sự có trong dữ liệu train của loài đó.
    """
    supported_sources = supported_species_sources(_class_labels, _disease_map)

    profiles = {}
    for species in _symptoms_data["species"]:
        source = species["source"]
        if species["code"] not in WEB_SPECIES or source not in supported_sources:
            continue
        species_rows = df[df["Animal_Type"] == source]

        symptom_codes = set()
        for column in SYMPTOM_COLUMNS:
            for text in species_rows[column]:
                code = symptom_map.get(text)
                if code is not None:
                    symptom_codes.add(code)

        # Ô số để trống -> trung vị của loài, riêng số ngày bệnh -> DEFAULT_DURATION_DAYS
        defaults = {}
        for field, column in NUMERIC_SOURCE_COLUMN.items():
            defaults[field] = float(statistics.median(species_rows[column]))
        defaults["duration_days"] = float(DEFAULT_DURATION_DAYS)

        diseases = set()
        for label in _class_labels:
            code = _disease_map.get(source + "|" + label)
            if code is not None:
                diseases.add(code)

        profiles[species["code"]] = {
            "source": source,
            "symptom_codes": symptom_codes,
            "breed_counts": _count_values(species_rows["Breed"]),
            "gender_counts": _count_values(species_rows["Gender"]),
            "defaults": defaults,
            "diseases": sorted(diseases),
        }
    return profiles


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _model, _pipeline, _class_labels, _disease_map, _yes_no_column_by_text
    global _symptom_text_by_code, _duration_text_by_days, _symptoms_data, _disease_species, _species_profiles
    print("[AI] Đọc dữ liệu và train model...")
    _symptoms_data = load_symptoms_json()
    symptom_map, _, _disease_map = load_mapping()
    _yes_no_column_by_text = build_yes_no_column_by_text()

    df = load_without_other()
    train_df = df
    if USE_SYMPTOM_PERMUTATION:
        train_df = augment_training_rows(df, RANDOM_STATE, add_noise=False)

    X_train = train_df.drop(columns=[TARGET_COLUMN])
    label_encoder = LabelEncoder()
    y_encoded = label_encoder.fit_transform(train_df[TARGET_COLUMN])
    _class_labels = list(label_encoder.classes_)

    pipeline = NotebookFeaturePipeline().fit(X_train, y_encoded, category_source=X_train)
    model = XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, **NOTEBOOK_XGB_PARAMS)
    model.fit(pipeline.transform(X_train), y_encoded)

    _symptom_text_by_code = _build_symptom_text_by_code(df, symptom_map)
    _duration_text_by_days = _build_duration_text_by_days(df)
    _species_profiles = _build_species_profiles(df, symptom_map)
    for species_code, profile in _species_profiles.items():
        for disease_code in profile["diseases"]:
            _disease_species[disease_code] = species_code

    _pipeline = pipeline
    _model = model
    print(f"[AI] Train xong: {len(df)} dòng ({len(train_df)} sau tăng cường), {len(_class_labels)} lớp, "
          f"{len(pipeline.selected_columns())} feature, {len(_species_profiles)} loài hiển thị")
    yield


# ─── FastAPI app ─────────────────────────────────────────────────────────────
app = FastAPI(title="PawCare AI — Chẩn đoán bệnh thú y", version="4.0.0", lifespan=lifespan)


# ─── Schemas ─────────────────────────────────────────────────────────────────
class PredictRequest(BaseModel):
    species: str                                 # VD: "DOG"
    symptom_codes: list[str]                     # VD: ["vomiting", "fever"], tối đa 4, thứ tự không quan trọng
    breed: Optional[str] = None                  # Không nhập -> lấy trung bình theo các giống của loài
    gender: Optional[str] = None                 # "MALE" / "FEMALE"; không nhập -> lấy trung bình hai giới
    # Không nhập -> điền trung vị của loài (số ngày bệnh -> 1). Giới hạn rộng chỉ để chặn số vô lý
    age: Optional[float] = Field(default=None, ge=0, le=60)
    weight: Optional[float] = Field(default=None, gt=0, le=2000)
    temperature: Optional[float] = Field(default=None, ge=30, le=45)
    heart_rate: Optional[float] = Field(default=None, ge=10, le=400)
    duration_days: Optional[float] = Field(default=None, ge=0, le=365)


class DiseaseResult(BaseModel):
    disease_code: str
    disease_vi: str
    probability: float
    severity: str


class PredictResponse(BaseModel):
    species: str
    top_disease: str
    top_disease_vi: str
    confidence: float
    severity: str
    top3: list[DiseaseResult]
    imputed_fields: list[str]   # tên tiếng Việt các ô đã tự điền vì người dùng bỏ trống
    supported: bool
    message: str


# ─── Dự đoán ─────────────────────────────────────────────────────────────────
def _find_disease_info(code: str) -> dict:
    for disease in _symptoms_data["diseases"]:
        if disease["code"] == code:
            return disease
    return {"code": code, "vi": code, "severity": "NORMAL"}


def _duration_text(days: int) -> str:
    """Chuỗi Duration model đã gặp; số ngày lạ thì vẫn ghi "N days" (Duration_Num vẫn đúng)."""
    if days in _duration_text_by_days:
        return _duration_text_by_days[days]
    return f"{days} days"


def _unique_symptom_codes(symptom_codes: list[str]) -> list[str]:
    unique_codes = []
    for code in symptom_codes:
        if code not in unique_codes:
            unique_codes.append(code)
    return unique_codes


def _build_rows(req: PredictRequest, profile: dict, symptom_codes: list[str]) -> tuple[list[dict], list[float], list[str]]:
    """Dựng các dòng đúng định dạng CSV để đưa vào model, kèm trọng số và danh sách ô đã tự điền.

    Ô số thiếu -> giá trị mặc định của loài (trung vị; số ngày bệnh = 1). Giống / giới tính thiếu thì không đoán bừa một giá trị
    mà tạo dòng cho MỖI giống / giới tính của loài, trọng số theo tần suất trong dữ liệu train.
    Mỗi tổ hợp lại nhân lên theo mọi thứ tự xếp triệu chứng vào Symptom_1..4 (QĐ-17).
    Xác suất cuối là trung bình có trọng số.
    """
    imputed_fields = []

    numeric_values = {}
    for field in NUMERIC_SOURCE_COLUMN:
        value = getattr(req, field)
        if value is None:
            numeric_values[field] = profile["defaults"][field]
            imputed_fields.append(NUMERIC_FIELD_VI[field])
        else:
            numeric_values[field] = value

    breed_counts = profile["breed_counts"]
    if req.breed is not None and req.breed in breed_counts:
        breed_options = {req.breed: 1}
    else:
        breed_options = breed_counts
        imputed_fields.append("giống")

    gender_counts = profile["gender_counts"]
    gender_source = None
    if req.gender is not None:
        gender_source = GENDER_SOURCE.get(req.gender.upper())
    if gender_source is not None and gender_source in gender_counts:
        gender_options = {gender_source: 1}
    else:
        gender_options = gender_counts
        imputed_fields.append("giới tính")

    symptom_texts = []
    for code in symptom_codes:
        symptom_texts.append(_symptom_text_by_code[code])

    duration_days = int(round(numeric_values["duration_days"]))

    rows = []
    weights = []
    for breed, breed_weight in breed_options.items():
        for gender, gender_weight in gender_options.items():
            base_row = {
                "Animal_Type": profile["source"],
                "Breed": breed,
                "Age": numeric_values["age"],
                "Gender": gender,
                "Weight": numeric_values["weight"],
                "Duration": _duration_text(duration_days),
                "Body_Temperature": numeric_values["temperature"],
                "Heart_Rate": numeric_values["heart_rate"],
            }
            order_rows = build_symptom_order_rows(base_row, symptom_texts, _yes_no_column_by_text)
            rows.extend(order_rows)
            for _ in order_rows:
                weights.append(breed_weight * gender_weight)
    return rows, weights, imputed_fields


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": _model is not None, "class_count": len(_class_labels)}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    if _model is None or _pipeline is None:
        raise HTTPException(status_code=503, detail="Model chưa sẵn sàng")

    profile = _species_profiles.get(req.species)
    if profile is None:
        raise HTTPException(status_code=400, detail="Loài không được hỗ trợ")

    symptom_codes = _unique_symptom_codes(req.symptom_codes)
    if len(symptom_codes) == 0:
        raise HTTPException(status_code=400, detail="Chọn ít nhất một triệu chứng")
    if len(symptom_codes) > MAX_SYMPTOMS:
        raise HTTPException(status_code=400, detail=f"Chọn tối đa {MAX_SYMPTOMS} triệu chứng")
    for code in symptom_codes:
        if code not in _symptom_text_by_code:
            raise HTTPException(status_code=400, detail=f"Triệu chứng không có trong dữ liệu huấn luyện: {code}")

    rows, weights, imputed_fields = _build_rows(req, profile, symptom_codes)
    scores = predict_disease_scores(_model, _pipeline, rows, weights, _class_labels,
                                    profile["source"], _disease_map)

    ranked = []
    for code, score in scores.items():
        ranked.append((score, code))
    ranked.sort(reverse=True)

    top3 = []
    for score, code in ranked[:3]:
        info = _find_disease_info(code)
        top3.append(DiseaseResult(
            disease_code=code,
            disease_vi=info["vi"],
            probability=round(score, 4),
            severity=info["severity"],
        ))

    top = top3[0]
    return PredictResponse(
        species=req.species,
        top_disease=top.disease_code,
        top_disease_vi=top.disease_vi,
        confidence=top.probability,
        severity=top.severity,
        top3=top3,
        imputed_fields=imputed_fields,
        supported=True,
        message="",
    )


@app.get("/symptoms")
def get_symptoms():
    """Dữ liệu cho trang chẩn đoán: loài, triệu chứng, giống, giá trị mặc định, thông tin bệnh.

    Chỉ trả loài trong WEB_SPECIES — hiện chỉ có chó (QĐ-18). Mỗi loài chỉ trả những triệu chứng /
    giống có trong dữ liệu train của loài đó.
    """
    species_list = []
    for species in _symptoms_data["species"]:
        profile = _species_profiles.get(species["code"])
        if profile is None:
            continue

        # Giữ thứ tự của symptoms.json để giao diện ổn định
        symptom_codes = []
        for symptom in _symptoms_data["symptoms"]:
            if symptom["code"] in profile["symptom_codes"]:
                symptom_codes.append(symptom["code"])

        species_list.append({
            "code": species["code"],
            "vi": species["vi"],
            "symptomCodes": symptom_codes,
            "breeds": sorted(profile["breed_counts"]),
            "diseaseCodes": profile["diseases"],
            "defaults": profile["defaults"],
        })

    # Chỉ trả triệu chứng và nhóm có loài nào đó dùng tới
    used_symptom_codes = set()
    for profile in _species_profiles.values():
        used_symptom_codes.update(profile["symptom_codes"])

    symptoms = []
    used_group_codes = set()
    for symptom in _symptoms_data["symptoms"]:
        if symptom["code"] in used_symptom_codes:
            symptoms.append(symptom)
            used_group_codes.add(symptom["group"])

    symptom_groups = []
    for group in _symptoms_data["symptomGroups"]:
        if group["code"] in used_group_codes:
            symptom_groups.append(group)

    diseases = []
    for disease in _symptoms_data["diseases"]:
        if disease["code"] in _disease_species:
            diseases.append({
                "code": disease["code"],
                "vi": disease["vi"],
                "species": _disease_species[disease["code"]],
                "severity": disease["severity"],
                "description": disease.get("description", ""),
                "advice": disease.get("advice", []),
            })

    return {
        "species": species_list,
        "symptomGroups": symptom_groups,
        "symptoms": symptoms,
        "diseases": diseases,
        "maxSymptoms": MAX_SYMPTOMS,
        "modelName": MODEL_NAME,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8001, reload=True)
