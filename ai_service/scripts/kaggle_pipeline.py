"""Xu ly du lieu theo dung cac buoc cua notebook Kaggle "Animal Disease Prediction EDA + XGBoost" (QD-17).

Nguon: https://www.kaggle.com/code/jasonrobinson1/animal-disease-prediction-eda-xgboost

Dung chung cho script danh gia (train_kaggle_replica.py) VA service (app.py) - cung ly do voi
load_cleaned_animal.py: hai noi dung feature lech nhau mot cot la model doan sai ma khong bao loi.

Luong du lieu:
  CSV / dong tao tu request -> add_derived_columns() -> NotebookFeaturePipeline.transform() -> model
"""

import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.preprocessing import LabelEncoder, StandardScaler

from load_cleaned_animal import load_mapping

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "ai_service" / "data" / "cleaned_animal_disease_prediction.csv"

TARGET_COLUMN = "Disease_Prediction"
OTHER_LABEL = "Other"          # nhan notebook dat cho benh hiem
OTHER_CODE = "other"           # ma benh tra ve cho frontend
RARE_THRESHOLD = 0.02          # notebook: benh chiem < 2% -> "Other"
SELECTED_FEATURE_COUNT = 20    # notebook: SelectKBest(k=20)

SYMPTOM_COLUMNS = ["Symptom_1", "Symptom_2", "Symptom_3", "Symptom_4"]
YES_NO_COLUMNS = ["Appetite_Loss", "Vomiting", "Diarrhea", "Coughing", "Labored_Breathing",
                  "Lameness", "Skin_Lesions", "Nasal_Discharge", "Eye_Discharge"]
# Notebook khong chuan hoa Heart_Rate - giu nguyen de tai hien dung
NUMERIC_FEATURES = ["Age", "Weight", "Body_Temperature", "Duration_Num"]
CATEGORICAL_FEATURES = ["Animal_Type", "Breed", "Gender", "Age_Group", "Weight_Category"]

# Tham so XGBoost notebook da chon (output cell 26) - model chay trong app.py (QD-17)
NOTEBOOK_XGB_PARAMS = {"subsample": 1.0, "n_estimators": 100, "max_depth": 6,
                       "learning_rate": 0.2, "colsample_bytree": 0.8}


# ─── Doc du lieu ─────────────────────────────────────────────────────────────

def load_and_prepare():
    """Cell 16-18: gom benh hiem thanh "Other" roi them cac cot suy ra."""
    df = pd.read_csv(DATA_PATH)

    frequencies = df[TARGET_COLUMN].value_counts(normalize=True)
    rare_classes = frequencies[frequencies < RARE_THRESHOLD].index
    df[TARGET_COLUMN] = df[TARGET_COLUMN].replace(rare_classes, OTHER_LABEL)

    return add_derived_columns(df)


def load_without_other():
    """QD-18: BO HAN cac dong benh < 2% (thay vi gom thanh "Other") roi them cac cot suy ra.

    Con 132 dong / 12 nhan. Dung chung nguong RARE_THRESHOLD voi notebook.
    """
    df = pd.read_csv(DATA_PATH)

    frequencies = df[TARGET_COLUMN].value_counts(normalize=True)
    kept_classes = frequencies[frequencies >= RARE_THRESHOLD].index
    df = df[df[TARGET_COLUMN].isin(kept_classes)].reset_index(drop=True)

    return add_derived_columns(df)


def add_derived_columns(df):
    """Cell 17-18: Yes/No -> 0/1, tach so nhiet do / so ngay, them nhom tuoi / can nang.

    Ap dung duoc cho ca CSV lan dong tao tu request (app.py). Thu tu cot giu y nhu notebook:
    colsample_bytree cua XGBoost chon cot theo vi tri, doi thu tu la ket qua lech.
    """
    df = df.copy()
    for column in YES_NO_COLUMNS:
        df[column] = (df[column] == "Yes").astype(int)

    df["Body_Temperature"] = df["Body_Temperature"].astype(str).str.replace("°C", "", regex=False).astype(float)

    df["Duration_Num"] = df["Duration"].str.extract(r"(\d+)", expand=False).astype(float)
    is_week = df["Duration"].str.contains("week")
    df.loc[is_week, "Duration_Num"] = df.loc[is_week, "Duration_Num"] * 7

    add_age_weight_groups(df)
    return df


def add_age_weight_groups(df):
    """Nhom tuoi / nhom can nang suy tu Age, Weight. Tach rieng de tang cuong du lieu tinh lai sau khi cong nhieu."""
    df["Age_Group"] = pd.cut(df["Age"], bins=[0, 1, 3, 5, 10, float("inf")],
                             labels=["Infant", "Young", "Adult", "Middle_Aged", "Senior"])

    weight_categories = []
    for _, row in df.iterrows():
        weight_categories.append(categorize_weight(row["Animal_Type"], row["Weight"]))
    df["Weight_Category"] = weight_categories


def categorize_weight(animal_type, weight):
    if animal_type == "Dog":
        bins = [0, 10, 25, 40, float("inf")]
    elif animal_type == "Cat":
        bins = [0, 4, 6, 8, float("inf")]
    else:
        return "NA"
    labels = ["Small", "Medium", "Large", "Giant"]
    return str(pd.cut([weight], bins=bins, labels=labels)[0])


# ─── Tang cuong du lieu (QD-18) ──────────────────────────────────────────────

# Cot so duoc cong nhieu; Duration_Num khong cong vi no di cung chuoi Duration (one-hot)
NOISE_COLUMNS = ["Age", "Weight", "Body_Temperature", "Heart_Rate"]
NOISE_RATIO = 0.05             # do lech chuan cua nhieu = 5% do lech chuan cua cot trong tap train


def augment_training_rows(train_df, random_state, add_noise):
    """Tang cuong CHI tap train (da qua add_derived_columns, con cot nhan).

    - Hoan vi trieu chung: moi dong sinh mot ban cho moi cach xep Symptom_1..4 (toi da 24),
      cot Yes/No giu nguyen. Khop voi luc du doan: app lay trung binh tren moi hoan vi.
    - add_noise=True: cac ban hoan vi (khong phai ban goc) duoc cong nhieu Gauss nho vao
      NOISE_COLUMNS, khong cho thap hon gia tri nho nhat cua cot trong tap train.
    """
    rng = np.random.default_rng(random_state)
    noise_scales = {}
    lower_bounds = {}
    for column in NOISE_COLUMNS:
        noise_scales[column] = NOISE_RATIO * float(train_df[column].std())
        lower_bounds[column] = float(train_df[column].min())

    augmented_rows = []
    for _, row in train_df.iterrows():
        symptom_texts = []
        for column in SYMPTOM_COLUMNS:
            symptom_texts.append(row[column])

        # Trieu chung trung nhau trong mot dong -> bo cac hoan vi lap lai
        orders = []
        for order in itertools.permutations(symptom_texts):
            if order not in orders:
                orders.append(order)

        for order_index, order in enumerate(orders):
            new_row = row.to_dict()
            for position, column in enumerate(SYMPTOM_COLUMNS):
                new_row[column] = order[position]
            # Ban dau tien la thu tu goc -> giu nguyen so lieu that
            if add_noise and order_index > 0:
                for column in NOISE_COLUMNS:
                    noisy_value = float(new_row[column]) + rng.normal(0.0, noise_scales[column])
                    new_row[column] = max(noisy_value, lower_bounds[column])
            augmented_rows.append(new_row)

    augmented = pd.DataFrame(augmented_rows, columns=train_df.columns)
    add_age_weight_groups(augmented)
    return augmented


# ─── Dung feature ────────────────────────────────────────────────────────────

class NotebookFeaturePipeline:
    """Cell 21-25: chuan hoa so, ma hoa nhom, one-hot cot chu, loc feature, chon 20 feature tot nhat.

    fit() hoc tren tap train, transform() ap dung y het cho tap test hoac dong tu request.
    """

    def fit(self, X, y_encoded, category_source):
        """category_source: notebook fit LabelEncoder tren gia tri cua CA train lan test,
        nen script danh gia truyen train + test vao day. app.py truyen toan bo du lieu."""
        X = X.copy()
        self.scaler = StandardScaler().fit(X[NUMERIC_FEATURES])
        X[NUMERIC_FEATURES] = self.scaler.transform(X[NUMERIC_FEATURES])

        # LabelEncoder danh so theo thu tu chu cai cua classes_ -> luu thanh dict de tra nhanh
        self.category_codes = {}
        for feature in CATEGORICAL_FEATURES:
            encoder = LabelEncoder().fit(category_source[feature].astype(str).unique())
            codes = {}
            for index, value in enumerate(encoder.classes_):
                codes[value] = index
            self.category_codes[feature] = codes
        X = self._encode_categories(X)

        # Cac cot chu con lai (Symptom_1..4, Duration) -> one-hot
        self.object_columns = list(X.select_dtypes(["object", "string"]).columns)
        X = pd.get_dummies(X, columns=self.object_columns)
        self.dummy_columns = list(X.columns)

        self.variance_filter = VarianceThreshold(threshold=0.01).fit(X)
        X = X.loc[:, self.variance_filter.get_support()]
        self.filtered_columns = list(X.columns)

        self.selector = SelectKBest(f_classif, k=SELECTED_FEATURE_COUNT).fit(X, y_encoded)
        return self

    def transform(self, X):
        X = X.copy()
        X[NUMERIC_FEATURES] = self.scaler.transform(X[NUMERIC_FEATURES])
        X = self._encode_categories(X)
        X = pd.get_dummies(X, columns=self.object_columns)
        # Gia tri chua gap luc train (vd. so ngay la) -> moi cot one-hot cua no = 0, giong align() cua notebook
        X = X.reindex(columns=self.dummy_columns, fill_value=0)
        X = X.loc[:, self.variance_filter.get_support()]
        return self.selector.transform(X)

    def selected_columns(self):
        selected = []
        for column, is_selected in zip(self.filtered_columns, self.selector.get_support()):
            if is_selected:
                selected.append(column)
        return selected

    def _encode_categories(self, X):
        for feature, codes in self.category_codes.items():
            encoded = []
            for value in X[feature].astype(str):
                # Gia tri chua gap (vd. nhom can nang khong co trong du lieu) -> -1 thay vi bao loi
                encoded.append(codes.get(value, -1))
            X[feature] = encoded
        return X


# ─── Du doan giong nhau o app.py va script danh gia ──────────────────────────

def build_yes_no_column_by_text():
    """Chuoi trieu chung trong cot chu -> cot Yes/No cung trieu chung (qua ma trong mapping_cleaned_animal.csv).

    VD: "Appetite Loss", "Loss of Appetite" -> "Appetite_Loss". Dung de dien 9 cot Yes/No
    tu cac trieu chung nguoi dung da chon.
    """
    symptom_map, column_map, _ = load_mapping()
    column_by_code = {}
    for column, code in column_map.items():
        column_by_code[code] = column

    column_by_text = {}
    for text, code in symptom_map.items():
        if code in column_by_code:
            column_by_text[text] = column_by_code[code]
    return column_by_text


def build_symptom_order_rows(base_row, symptom_texts, yes_no_column_by_text):
    """Mot dong cho MOI thu tu xep trieu chung vao Symptom_1..4 (toi da 4! = 24 dong).

    Notebook one-hot theo vi tri o (Symptom_1_Coughing khac Symptom_3_Coughing), nen cung bo
    trieu chung nhung chon khac thu tu se ra ket qua khac. Lay trung binh tren moi thu tu thi
    ket qua khong phu thuoc cach bam. O thua (chon < 4 trieu chung) de trong.
    """
    yes_no_values = {}
    for column in YES_NO_COLUMNS:
        yes_no_values[column] = "No"
    for text in symptom_texts:
        column = yes_no_column_by_text.get(text)
        if column is not None:
            yes_no_values[column] = "Yes"

    rows = []
    for order in itertools.permutations(symptom_texts):
        row = dict(base_row)
        row.update(yes_no_values)
        for index, column in enumerate(SYMPTOM_COLUMNS):
            if index < len(order):
                row[column] = order[index]
            else:
                row[column] = ""
        rows.append(row)
    return rows


def supported_species_sources(class_labels, disease_map):
    """Loai co it nhat mot lop benh cu the (khong phai "Other") -> duoc hien tren giao dien.

    Meo chi co 1 dong Gastroenteritis (mapping da bo vi duoi nguong) va tho khong co lop nao
    -> hai loai nay luon ra "Other" nen bi an (QD-17).
    """
    known_labels = set(class_labels)
    sources = set()
    for key in disease_map:
        species_source, label = key.split("|", 1)
        if label != OTHER_LABEL and label in known_labels:
            sources.add(species_source)
    return sources


def disease_code_of(species_source, label, disease_map):
    """Nhan notebook -> ma benh symptoms.json. None = lop khong thuoc loai nay (bi species mask bo)."""
    if label == OTHER_LABEL:
        return OTHER_CODE
    return disease_map.get(species_source + "|" + label)


def predict_disease_scores(model, pipeline, rows, weights, class_labels, species_source, disease_map):
    """Du doan cho cac dong, lay trung binh co trong so, roi species mask + cong cac lop cung benh.

    Tra ve dict ma benh -> xac suat, tong = 1. "Parvovirus" va "Canine Parvovirus" deu
    anh xa ve "parvo" nen duoc cong thanh mot (QD-17).
    """
    frame = add_derived_columns(pd.DataFrame(rows))
    X = pipeline.transform(frame)
    probabilities = np.average(model.predict_proba(X), axis=0, weights=weights)

    scores = {}
    for index, label in enumerate(class_labels):
        code = disease_code_of(species_source, label, disease_map)
        if code is None:
            continue
        scores[code] = scores.get(code, 0.0) + float(probabilities[index])

    total = 0.0
    for score in scores.values():
        total += score
    if total > 0:
        for code in scores:
            scores[code] = scores[code] / total
    return scores
