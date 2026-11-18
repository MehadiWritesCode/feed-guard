/*
 * FeedGuard - An AI-powered Chrome extension that protects your mental health on Facebook.
 * Copyright (C) 2026 Md. Mehadi Hasan
 *
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Licensed under the GNU AGPL-3.0-only, with additional terms under
 * Section 7 of the AGPL-3.0. See LICENSE and NOTICE for details.
 *
 * Original Author: Md. Mehadi Hasan
 */

import os
import glob
import time
from models.bn_text_utils import normalize_bn_text
import pandas as pd
import joblib

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import MultinomialNB
from sklearn.tree import DecisionTreeClassifier
from sklearn.svm import LinearSVC
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import RandomForestClassifier, AdaBoostClassifier, GradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV

RANDOM_STATE = 42
DATA_DIR = "data/bangla_clickbait"

# BanglaBait (Kaggle: motaharmahtab/banglabait-bangla-clickbait-dataset) ships
# headline + binary clickbait label. Column names vary slightly between
# releases/splits, so we try a few candidates for each — same approach as
# train_toxicity_bn.py / train_emotion_bn.py.
TEXT_COL_CANDIDATES = ["headline", "title", "news_title", "text", "sentence"]
LABEL_COL_CANDIDATES = ["label", "clickbait", "class", "is_clickbait"]


def _pick_column(columns_lower_map, candidates, kind):
    for c in candidates:
        if c in columns_lower_map:
            return columns_lower_map[c]
    raise KeyError(
        f"Could not find a {kind} column. Candidates tried: {candidates}. "
        f"Columns found: {list(columns_lower_map.values())}. "
        f"Edit TEXT_COL_CANDIDATES/LABEL_COL_CANDIDATES in this script to match."
    )


def load_one_csv(path):
    df = pd.read_csv(path)
    columns_lower_map = {c.lower(): c for c in df.columns}

    text_col = _pick_column(columns_lower_map, TEXT_COL_CANDIDATES, "text")
    label_col = _pick_column(columns_lower_map, LABEL_COL_CANDIDATES, "label")

    out = pd.DataFrame()
    out["content"] = df[text_col].astype(str).str.strip()
    out["label"] = pd.to_numeric(df[label_col], errors="coerce")
    return out


# Pick up whatever CSV(s) the user dropped in DATA_DIR and combine them — we
# do our own stratified split below, so we don't need to respect any
# original train/val/test split the dataset ships with.
csv_paths = sorted(glob.glob(os.path.join(DATA_DIR, "*.csv")))

if not csv_paths:
    raise FileNotFoundError(
        f"No CSV files found in {DATA_DIR}/. Download the Kaggle dataset "
        f"'motaharmahtab/banglabait-bangla-clickbait-dataset' and place the "
        f"CSV file(s) inside {DATA_DIR}/."
    )

print(f"Found {len(csv_paths)} CSV file(s): {csv_paths}")
frames = [load_one_csv(p) for p in csv_paths]
df = pd.concat(frames, ignore_index=True)

# NEW: same normalization used at serve time (bn_text_utils, shared with
# toxicity.py / emotion.py) — keeps train/serve in sync.
df["content"] = df["content"].apply(normalize_bn_text)
df = df[df["content"].str.len() > 0].reset_index(drop=True)

df = df.dropna(subset=["label"]).reset_index(drop=True)
df["label"] = df["label"].astype(int)  # 1 = clickbait, 0 = not

print(f"Loaded {len(df)} rows")
print(f"Label balance:\n{df['label'].value_counts(normalize=True)}")

# Split ourselves (80/20, stratified)
train_df, test_df = train_test_split(
    df, test_size=0.2, random_state=RANDOM_STATE, stratify=df["label"]
)

X_train, y_train = train_df["content"], train_df["label"]
X_test, y_test = test_df["content"], test_df["label"]

from scipy.sparse import hstack

word_vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2))
char_vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(2, 5), analyzer="char_wb")

X_train_word = word_vectorizer.fit_transform(X_train)
X_test_word = word_vectorizer.transform(X_test)

X_train_char = char_vectorizer.fit_transform(X_train)
X_test_char = char_vectorizer.transform(X_test)

X_train_vec = hstack([X_train_word, X_train_char]).tocsr()
X_test_vec = hstack([X_test_word, X_test_char]).tocsr()

# Same 9-model lineup as train_toxicity_bn.py / train_emotion_bn.py, for
# consistency/comparison across all self-trained bn models.
models = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000, random_state=RANDOM_STATE, class_weight="balanced"
    ),
    "KNN": KNeighborsClassifier(n_neighbors=7),  # no class_weight support
    "Naive Bayes": MultinomialNB(),  # no class_weight support
    "Decision Tree": DecisionTreeClassifier(
        max_depth=50, random_state=RANDOM_STATE, class_weight="balanced"
    ),
    "SVM (LinearSVC)": LinearSVC(
        random_state=RANDOM_STATE, max_iter=2000, class_weight="balanced"
    ),
    "ANN (MLP)": MLPClassifier(
        hidden_layer_sizes=(64, 32), max_iter=300, random_state=RANDOM_STATE
    ),  # no class_weight support
    "Random Forest (Bagging)": RandomForestClassifier(
        n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1, class_weight="balanced"
    ),
    "AdaBoost": AdaBoostClassifier(n_estimators=200, random_state=RANDOM_STATE),
    "Gradient Boosting": GradientBoostingClassifier(n_estimators=200, random_state=RANDOM_STATE),
}

LABEL_NAMES = ["not_clickbait", "clickbait"]

results = {}
trained = {}

for name, model in models.items():
    t0 = time.time()
    print(f"\n🔄 Training {name}...")
    model.fit(X_train_vec, y_train)
    preds = model.predict(X_test_vec)
    acc = accuracy_score(y_test, preds)
    results[name] = acc
    trained[name] = model
    print(f"===== {name} ({time.time() - t0:.1f}s) =====")
    print(f"Accuracy: {acc:.4f}")
    # labels=[0,1] passed explicitly so target_names lines up correctly
    # (see train_emotion_bn.py comment for why this matters).
    print(classification_report(y_test, preds, labels=[0, 1], target_names=LABEL_NAMES))

print("\n===== Summary (best to worst) =====")
for name, acc in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} {acc:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} ({results[best_name]:.4f} accuracy)")

# clickbait.py needs predict_proba for a 0-1 score; LinearSVC doesn't have one
if not hasattr(best_model, "predict_proba"):
    print(f"\n🔧 {best_name} has no predict_proba — calibrating with CalibratedClassifierCV...")
    t0 = time.time()
    calibrated = CalibratedClassifierCV(best_model, method="sigmoid", cv=5)
    calibrated.fit(X_train_vec, y_train)
    calib_preds = calibrated.predict(X_test_vec)
    calib_acc = accuracy_score(y_test, calib_preds)
    print(f"Calibrated accuracy: {calib_acc:.4f} (uncalibrated was {results[best_name]:.4f}) ({time.time() - t0:.1f}s)")
    best_model = calibrated

os.makedirs("models", exist_ok=True)
joblib.dump(best_model, "models/clickbait_model_bn.pkl")
joblib.dump((word_vectorizer, char_vectorizer), "models/clickbait_vectorizer_bn.pkl")
joblib.dump(best_name, "models/clickbait_model_name_bn.pkl")

print("✅ Saved models/clickbait_model_bn.pkl, clickbait_vectorizer_bn.pkl, clickbait_model_name_bn.pkl")
