"""Model chan doan cho dung CO TRIEU CHUNG, chi hoc tu dong cho (thi nghiem thay model QD-18).

Khac QD-18 (ly do: reports/parvo_bias_diagnosis.md):
  - Moi trieu chung la mot co 0/1, khong phu thuoc o Symptom_1..4, gop "Appetite Loss" / "Loss of Appetite"
  - Khong dung cot Yes/No (mau thuan voi cot chu), khong SelectKBest
  - Chi train dong cho, hai lop parvo gop truoc khi train

Mot "ban ghi" la dict cung ten truong voi PredictRequest cua app.py:
  symptom_codes, age, weight, duration_days, temperature, heart_rate, breed, gender (None = bo trong)

Chi de import.
"""

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import BernoulliNB, GaussianNB
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from kaggle_pipeline import NOTEBOOK_XGB_PARAMS

RANDOM_STATE = 42

# Bo o -> cac truong so duoc dung. "OG" = O + giong + gioi tinh
NUMERIC_FIELDS_BY_SET = {
    "S": [],
    "O": ["age", "weight", "duration_days"],
    "OG": ["age", "weight", "duration_days"],
    "F": ["age", "weight", "duration_days", "temperature", "heart_rate"],
}
CATEGORY_FIELDS_BY_SET = {"S": [], "O": [], "OG": ["breed", "gender"], "F": []}

# Moi dong train sinh them MASK_COPIES ban, moi o so bi xoa voi xac suat MASK_PROBABILITY
MASK_COPIES = 4
MASK_PROBABILITY = 0.5

# Nhan chia giua co trieu chung (Bernoulli) va o so (Gauss) trong Naive Bayes
NB_VARIANCE_SMOOTHING = 0.1

FOREST_TREES = 100


class MixedNaiveBayes:
    """Naive Bayes: co 0/1 dung Bernoulli, o so dung Gauss, cong log xac suat."""

    def __init__(self, flag_count, balanced):
        self.flag_count = flag_count
        self.balanced = balanced

    def fit(self, X, y):
        class_count = len(np.unique(y))
        priors = np.bincount(y, minlength=class_count) / len(y)
        if self.balanced:
            priors = np.full(class_count, 1.0 / class_count)
        self.priors = priors
        self.flag_model = BernoulliNB(class_prior=priors).fit(X[:, :self.flag_count], y)
        self.numeric_model = None
        if X.shape[1] > self.flag_count:
            self.numeric_model = GaussianNB(priors=priors, var_smoothing=NB_VARIANCE_SMOOTHING)
            self.numeric_model.fit(X[:, self.flag_count:], y)
        return self

    def predict_proba(self, X):
        log_scores = self.flag_model.predict_joint_log_proba(X[:, :self.flag_count])
        if self.numeric_model is not None:
            # Prior da nam trong phan co -> tru di mot lan cho khoi tinh hai lan
            log_scores = log_scores + self.numeric_model.predict_joint_log_proba(X[:, self.flag_count:])
            log_scores = log_scores - np.log(self.priors)
        log_scores = log_scores - log_scores.max(axis=1, keepdims=True)
        scores = np.exp(log_scores)
        return scores / scores.sum(axis=1, keepdims=True)


def make_classifier(algorithm, flag_count, balanced):
    if algorithm == "lr":
        return LogisticRegression(C=1.0, max_iter=2000)
    if algorithm == "lr_strong":
        return LogisticRegression(C=0.1, max_iter=2000)
    if algorithm == "nb":
        return MixedNaiveBayes(flag_count, balanced)
    if algorithm == "rf":
        return RandomForestClassifier(n_estimators=FOREST_TREES, random_state=RANDOM_STATE, n_jobs=1)
    if algorithm == "xgb":
        return XGBClassifier(eval_metric="mlogloss", random_state=RANDOM_STATE, n_jobs=1, **NOTEBOOK_XGB_PARAMS)
    raise ValueError(algorithm)


class DogSymptomModel:
    """feature_set: S / O / OG / F; algorithm: xem make_classifier; balanced: can bang lop;
    missing: "median" (dien trung vi), "mask" (train them ban bi xoa o so roi dien trung vi),
             "separate" (moi bo o nhap mot model rieng, chi voi F)."""

    def __init__(self, feature_set, algorithm, balanced, missing):
        self.feature_set = feature_set
        self.algorithm = algorithm
        self.balanced = balanced
        self.missing = missing

    def fit(self, records, labels):
        self.classes = sorted(set(labels))
        y = np.array([self.classes.index(label) for label in labels])

        if self.missing == "separate":
            # Doan theo nhung o nguoi dung thuc su nhap: co du F thi dung F, thieu thi dung O, thieu nua thi S
            self.sub_models = {}
            for subset in ("S", "O", "F"):
                self.sub_models[subset] = DogSymptomModel(subset, self.algorithm, self.balanced, "median")
                self.sub_models[subset].fit(records, labels)
            return self

        self.vocabulary = sorted({code for record in records for code in record["symptom_codes"]})
        self._learn_fill_values(records)
        train_records = list(records)
        train_y = list(y)
        if self.missing == "mask":
            masked, masked_y = self._masked_copies(records, y)
            train_records = train_records + masked
            train_y = train_y + masked_y
        train_y = np.array(train_y)

        X = self._to_matrix(train_records)
        self.classifier = make_classifier(self.algorithm, len(self.vocabulary), self.balanced)
        if self.balanced and self.algorithm != "nb":
            self.classifier.fit(X, train_y, sample_weight=compute_sample_weight("balanced", train_y))
        else:
            self.classifier.fit(X, train_y)
        return self

    def predict_proba(self, records):
        """Ma tran xac suat, cot theo self.classes."""
        if self.missing == "separate":
            rows = [self.sub_models[self._subset_of(record)].predict_proba([record])[0] for record in records]
            return np.array(rows)
        return self.classifier.predict_proba(self._to_matrix(records))

    def predict_scores(self, record):
        probabilities = self.predict_proba([record])[0]
        return {code: float(value) for code, value in zip(self.classes, probabilities)}

    # ─── Noi bo ──────────────────────────────────────────────────────────────

    def _subset_of(self, record):
        for subset in ("F", "O"):
            if all(record[field] is not None for field in NUMERIC_FIELDS_BY_SET[subset]):
                return subset
        return "S"

    def _learn_fill_values(self, records):
        self.numeric_fields = NUMERIC_FIELDS_BY_SET[self.feature_set]
        self.medians = {}
        self.means = {}
        self.stds = {}
        for field in self.numeric_fields:
            values = np.array([record[field] for record in records], dtype=float)
            self.medians[field] = float(np.median(values))
            self.means[field] = float(values.mean())
            self.stds[field] = max(float(values.std()), 1e-6)

        # Giong / gioi tinh bo trong -> dien tan suat trong tap train (khong doan bua mot gia tri)
        self.category_values = {}
        self.category_rates = {}
        for field in CATEGORY_FIELDS_BY_SET[self.feature_set]:
            values = [record[field] for record in records]
            self.category_values[field] = sorted(set(values))
            self.category_rates[field] = [values.count(value) / len(values) for value in self.category_values[field]]

    def _masked_copies(self, records, y):
        rng = np.random.default_rng(RANDOM_STATE)
        masked = []
        masked_y = []
        for record, label in zip(records, y):
            for _ in range(MASK_COPIES):
                copy = dict(record)
                for field in self.numeric_fields:
                    if rng.random() < MASK_PROBABILITY:
                        copy[field] = None
                masked.append(copy)
                masked_y.append(label)
        return masked, masked_y

    def _to_matrix(self, records):
        rows = []
        for record in records:
            row = [1.0 if code in record["symptom_codes"] else 0.0 for code in self.vocabulary]
            for field in self.numeric_fields:
                value = record[field]
                if value is None:
                    value = self.medians[field]
                row.append((value - self.means[field]) / self.stds[field])
            for field, values in self.category_values.items():
                if record[field] in values:
                    row.extend([1.0 if record[field] == value else 0.0 for value in values])
                else:
                    row.extend(self.category_rates[field])
            rows.append(row)
        return np.array(rows, dtype=float)
