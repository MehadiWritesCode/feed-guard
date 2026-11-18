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
import re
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
DATA_DIR = "data/bangla_emotion"

# Same label order/names as the English model (train_emotion.py / emotion.py)
# so the two pipelines stay drop-in compatible.
LABEL_NAMES = ["sadness", "joy", "love", "anger", "fear", "surprise"]

# EmoNoBa (Kaggle: saifsust/emonoba) ships as separate Train/Val/Test CSVs,
# multi-label (one 0/1 column per emotion). Column names vary slightly
# between releases, so we try a few candidates for each — same approach as
# train_toxicity_bn.py / train_fake_news_bn.py.
TEXT_COL_CANDIDATES = ["data", "text", "sentence", "comment", "comments"]
LABEL_COL_CANDIDATES = {
    "sadness": ["sadness", "sad"],
    "joy": ["joy", "happy", "happiness"],
    "love": ["love"],
    "anger": ["anger", "angry"],
    "fear": ["fear"],
    "surprise": ["surprise", "surprised"],
}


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

    label_cols = {}
    for label_name, candidates in LABEL_COL_CANDIDATES.items():
        label_cols[label_name] = _pick_column(columns_lower_map, candidates, label_name)

    out = pd.DataFrame()
    out["content"] = df[text_col].astype(str).str.strip()
    for label_name, col in label_cols.items():
        out[label_name] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    return out


# Pick up whatever CSV(s) the user dropped in DATA_DIR (Train.csv, Val.csv,
# Test.csv, or any other names/casing) and combine them — we do our own
# stratified split below, so we don't need to respect the original split.
csv_paths = sorted(glob.glob(os.path.join(DATA_DIR, "*.csv")))

if not csv_paths:
    raise FileNotFoundError(
        f"No CSV files found in {DATA_DIR}/. Download the Kaggle dataset "
        f"'saifsust/emonoba' and place the CSV file(s) inside {DATA_DIR}/."
    )

print(f"Found {len(csv_paths)} CSV file(s): {csv_paths}")
frames = [load_one_csv(p) for p in csv_paths]
df = pd.concat(frames, ignore_index=True)

# NEW: same normalization used at serve time (bn_text_utils, shared with
# toxicity.py / train_toxicity_bn.py) — keeps train/serve in sync.
df["content"] = df["content"].apply(normalize_bn_text)
df = df[df["content"].str.len() > 0].reset_index(drop=True)

# Collapse multi-label -> single-label: keep only rows where exactly ONE
# emotion is marked 1, so this stays a clean multi-class problem compatible
# with emotion.py's predict_proba()-over-classes design (same as the
# English dair-ai/emotion model).
label_sum = df[LABEL_NAMES].sum(axis=1)
df = df[label_sum == 1].reset_index(drop=True)
df["label"] = df[LABEL_NAMES].idxmax(axis=1)

print(f"Loaded {len(df)} single-label rows after filtering")
print(f"Label balance:\n{df['label'].value_counts(normalize=True)}")

# Dataset comes pre-combined from multiple files, split it ourselves (80/20, stratified)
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

# Same 9-model lineup as train_toxicity_bn.py, for consistency/comparison.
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
    print(classification_report(y_test, preds, target_names=LABEL_NAMES))

print("\n===== Summary (best to worst) =====")
for name, acc in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} {acc:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} ({results[best_name]:.4f} accuracy)")

# emotion.py needs predict_proba for per-emotion scores; LinearSVC doesn't have one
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
joblib.dump(best_model, "models/emotion_model_bn.pkl")
# Save both vectorizers as a tuple so emotion.py can rebuild the same word+char feature space
joblib.dump((word_vectorizer, char_vectorizer), "models/emotion_vectorizer_bn.pkl")
joblib.dump(LABEL_NAMES, "models/emotion_labels_bn.pkl")
joblib.dump(best_name, "models/emotion_model_name_bn.pkl")

print("✅ Saved models/emotion_model_bn.pkl, emotion_vectorizer_bn.pkl, emotion_labels_bn.pkl, emotion_model_name_bn.pkl")
