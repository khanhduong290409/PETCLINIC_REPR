"""Bản thử nghiệm QĐ-19 (đã rút khỏi web 2026-11-23, người dùng chọn quay lại QĐ-18) — Naive Bayes trên cờ triệu chứng.

Train lúc khởi động trên 48 dòng chó + 4 dòng tên bệnh đồng nghĩa. Không dùng giống, giới tính, nhiệt độ, nhịp tim.
Số trung thực và giới hạn: QĐ-19 trong DECISIONS.md, reports/dog_symptom_metrics.md. Web dùng app.py (QĐ-18).

Giữ để so sánh, chạy cổng khác:
    uvicorn app_qd19:app --port 8003
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# Module xử lý dữ liệu nằm trong scripts/ để script đánh giá import trực tiếp được
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from dog_symptom_data import DOG_SOURCE, load_dog_records  # noqa: E402
from dog_symptom_model import DogSymptomModel  # noqa: E402
from load_cleaned_animal import load_symptoms_json  # noqa: E402

MODEL_NAME = "Naive Bayes"

# Cấu hình do quy trình trong train_dog_symptom.py chọn (bộ ô O: triệu chứng + tuổi, cân nặng, số ngày)
MODEL_SETTINGS = {"feature_set": "O", "algorithm": "nb", "balanced": True, "missing": "mask"}

# Nhiệt độ hiệu chỉnh xác suất (> 1 làm model bớt tự tin, không đổi bệnh đứng đầu), chọn bằng CV trên tập train
# như check_dog_symptom.py (cấu hình RULE); 5.0 là giá trị lớn nhất trong lưới thử
TEMPERATURE = 5.0

# Web chỉ chẩn đoán cho chó (QĐ-18)
DOG_CODE = "DOG"

# CSV có đúng 4 ô Symptom_1..4 nên model chưa từng thấy hơn 4 triệu chứng cùng lúc
MAX_SYMPTOMS = 4

# Tên tiếng Việt của các ô số model dùng, trong thông báo "đã tự điền"
NUMERIC_FIELD_VI = {"age": "tuổi", "weight": "cân nặng", "duration_days": "số ngày bệnh"}

# ─── Trạng thái toàn cục, dựng một lần lúc khởi động ─────────────────────────
_model: Optional[DogSymptomModel] = None
_symptoms_data: dict = {}
_symptom_codes: set[str] = set()     # triệu chứng model đã thấy ở chó
_breeds: list[str] = []
_defaults: dict[str, float] = {}     # trung vị các ô số của chó, dùng hiển thị gợi ý


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return float(ordered[middle])
    return float((ordered[middle - 1] + ordered[middle]) / 2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _model, _symptoms_data, _symptom_codes, _breeds, _defaults
    print("[AI] Đọc dữ liệu và train model...")
    _symptoms_data = load_symptoms_json()
    records, labels = load_dog_records()

    _model = DogSymptomModel(**MODEL_SETTINGS).fit(records, labels)
    _symptom_codes = set(_model.vocabulary)
    _breeds = sorted({record["breed"] for record in records})

    # tuổi / cân nặng / số ngày: đúng trung vị model dùng để điền; nhiệt độ / nhịp tim chỉ để làm gợi ý trên giao diện
    _defaults = {}
    for field in ("age", "weight", "temperature", "heart_rate", "duration_days"):
        _defaults[field] = _median([record[field] for record in records])
    print(f"[AI] Train xong: {len(records)} dòng chó, {len(_model.classes)} bệnh, {len(_symptom_codes)} triệu chứng")
    yield


# ─── FastAPI app ─────────────────────────────────────────────────────────────
app = FastAPI(title="PawCare AI — Chẩn đoán bệnh thú y", version="5.0.0", lifespan=lifespan)


# ─── Schemas ─────────────────────────────────────────────────────────────────
class PredictRequest(BaseModel):
    species: str                                 # VD: "DOG"
    symptom_codes: list[str]                     # VD: ["vomiting", "fever"], tối đa 4, thứ tự không quan trọng
    # Model QĐ-19 không dùng giống, giới tính, nhiệt độ, nhịp tim — vẫn nhận để frontend không phải đổi
    breed: Optional[str] = None
    gender: Optional[str] = None
    # Không nhập -> điền trung vị của chó. Giới hạn rộng chỉ để chặn số vô lý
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


def _unique_symptom_codes(symptom_codes: list[str]) -> list[str]:
    unique_codes = []
    for code in symptom_codes:
        if code not in unique_codes:
            unique_codes.append(code)
    return unique_codes


def _calibrate(scores: dict[str, float]) -> dict[str, float]:
    """Làm xác suất bớt quá tự tin; giữ nguyên thứ hạng các bệnh."""
    scaled = {}
    for code, value in scores.items():
        scaled[code] = max(value, 1e-9) ** (1.0 / TEMPERATURE)
    total = sum(scaled.values())
    result = {}
    for code, value in scaled.items():
        result[code] = value / total
    return result


@app.get("/health")
def health():
    class_count = 0
    if _model is not None:
        class_count = len(_model.classes)
    return {"status": "ok", "model_loaded": _model is not None, "class_count": class_count}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    if _model is None:
        raise HTTPException(status_code=503, detail="Model chưa sẵn sàng")
    if req.species != DOG_CODE:
        raise HTTPException(status_code=400, detail="Loài không được hỗ trợ")

    symptom_codes = _unique_symptom_codes(req.symptom_codes)
    if len(symptom_codes) == 0:
        raise HTTPException(status_code=400, detail="Chọn ít nhất một triệu chứng")
    if len(symptom_codes) > MAX_SYMPTOMS:
        raise HTTPException(status_code=400, detail=f"Chọn tối đa {MAX_SYMPTOMS} triệu chứng")
    for code in symptom_codes:
        if code not in _symptom_codes:
            raise HTTPException(status_code=400, detail=f"Triệu chứng không có trong dữ liệu huấn luyện: {code}")

    record = {
        "symptom_codes": symptom_codes,
        "age": req.age,
        "weight": req.weight,
        "duration_days": req.duration_days,
    }
    # Ô model không dùng thì không báo "đã tự điền"
    imputed_fields = []
    for field, name in NUMERIC_FIELD_VI.items():
        if record[field] is None:
            imputed_fields.append(name)

    scores = _calibrate(_model.predict_scores(record))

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
    """Dữ liệu cho trang chẩn đoán: loài (chỉ chó), triệu chứng, giống, giá trị gợi ý, thông tin bệnh."""
    # Giữ thứ tự của symptoms.json để giao diện ổn định
    symptoms = []
    used_group_codes = set()
    for symptom in _symptoms_data["symptoms"]:
        if symptom["code"] in _symptom_codes:
            symptoms.append(symptom)
            used_group_codes.add(symptom["group"])

    symptom_groups = []
    for group in _symptoms_data["symptomGroups"]:
        if group["code"] in used_group_codes:
            symptom_groups.append(group)

    disease_codes = []
    if _model is not None:
        disease_codes = _model.classes

    species_list = []
    for species in _symptoms_data["species"]:
        if species["source"] != DOG_SOURCE:
            continue
        species_list.append({
            "code": species["code"],
            "vi": species["vi"],
            "symptomCodes": [symptom["code"] for symptom in symptoms],
            "breeds": _breeds,
            "diseaseCodes": disease_codes,
            "defaults": _defaults,
        })

    diseases = []
    for disease in _symptoms_data["diseases"]:
        if disease["code"] in disease_codes:
            diseases.append({
                "code": disease["code"],
                "vi": disease["vi"],
                "species": DOG_CODE,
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
    uvicorn.run("app_qd19:app", host="0.0.0.0", port=8003, reload=True)
