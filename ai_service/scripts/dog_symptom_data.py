"""Ban ghi va nhan cua cho de train DogSymptomModel (QD-19) - dung cho app_qd19.py (thu nghiem).

Giong het cach train_dog_symptom.py dung du lieu (kiem tra bang cach so hai danh sach), nhung KHONG import
app nao de app_qd19.py import duoc module nay ma khong bi vong.

Chi de import.
"""

import pandas as pd

from kaggle_pipeline import (
    DATA_PATH,
    SYMPTOM_COLUMNS,
    TARGET_COLUMN,
    add_derived_columns,
    disease_code_of,
    load_without_other,
)
from load_cleaned_animal import load_mapping

DOG_SOURCE = "Dog"

# Ten benh dong nghia (QD-16) chi co vai dong, khong du nguong 2% nen bi load_without_other() bo. Chi dung de train
EXTRA_LABELS = ["Distemper", "Canine Cough", "Bordetella Infection"]

GENDER_CODE = {"Male": "MALE", "Female": "FEMALE"}


def symptom_codes_of(row, symptom_map):
    codes = []
    for column in SYMPTOM_COLUMNS:
        code = symptom_map.get(row[column])
        if code is not None and code not in codes:
            codes.append(code)
    return codes


def to_record(row, symptom_map):
    return {
        "symptom_codes": symptom_codes_of(row, symptom_map),
        "breed": row["Breed"],
        "gender": GENDER_CODE.get(row["Gender"]),
        "age": float(row["Age"]),
        "weight": float(row["Weight"]),
        "temperature": float(row["Body_Temperature"]),
        "heart_rate": float(row["Heart_Rate"]),
        "duration_days": float(row["Duration_Num"]),
    }


def load_dog_records():
    """(ban ghi, nhan): 48 dong cho + 4 dong ten dong nghia, parvo da gop."""
    symptom_map, _, disease_map = load_mapping()

    main_rows = load_without_other()
    main_rows = main_rows[main_rows["Animal_Type"] == DOG_SOURCE]

    raw = add_derived_columns(pd.read_csv(DATA_PATH))
    extra_rows = raw[(raw["Animal_Type"] == DOG_SOURCE) & raw[TARGET_COLUMN].isin(EXTRA_LABELS)]

    records = []
    labels = []
    for rows in (main_rows, extra_rows):
        for _, row in rows.iterrows():
            records.append(to_record(row, symptom_map))
            labels.append(disease_code_of(DOG_SOURCE, row[TARGET_COLUMN], disease_map))
    return records, labels
