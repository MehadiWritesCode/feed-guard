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
DATA_DIR = "data/bangla_hate"
DATA_PATH = os.path.join(DATA_DIR, "bengali_hate_speech.csv")

# The Kaggle "bengali-hate-speech-dataset" (naurosromim) ships a single CSV
TEXT_COL_CANDIDATES = ["sentence", "text", "comment", "comments"]
LABEL_COL_CANDIDATES = ["hate", "label", "Hate"]


def _pick_column(df, candidates, kind):
    for c in candidates:
        if c in df.columns:
            return c
    raise KeyError(
        f"Could not find a {kind} column in {DATA_PATH}. "
        f"Columns found: {list(df.columns)}. "
        f"Edit TEXT_COL_CANDIDATES/LABEL_COL_CANDIDATES in this script to match."
    )


if not os.path.exists(DATA_PATH):
    raise FileNotFoundError(
        f"Missing {DATA_PATH}. Download the Kaggle dataset "
        f"'naurosromim/bengali-hate-speech-dataset' and place the CSV at this path."
    )

df = pd.read_csv(DATA_PATH)
text_col = _pick_column(df, TEXT_COL_CANDIDATES, "text")
label_col = _pick_column(df, LABEL_COL_CANDIDATES, "label")

df = df[[text_col, label_col]].rename(columns={text_col: "content", label_col: "label"})
df["content"] = df["content"].astype(str).str.strip()

# NEW: apply normalization before anything else
df["content"] = df["content"].apply(normalize_bn_text)

df = df[df["content"].str.len() > 0].reset_index(drop=True)
df["label"] = df["label"].astype(int)  # 1 = hate/toxic, 0 = not

print(f"Loaded {len(df)} rows")
print(f"Label balance:\n{df['label'].value_counts(normalize=True)}")

# Dataset comes as one file, so split it ourselves (80/20, stratified)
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

# Same model lineup as the other self-trained models, for consistency/comparison.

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
    print(classification_report(y_test, preds, target_names=["not_hate", "hate"]))

print("\n===== Summary (best to worst) =====")
for name, acc in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} {acc:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} ({results[best_name]:.4f} accuracy)")

# toxicity.py needs predict_proba for a 0-1 score; LinearSVC doesn't have one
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
joblib.dump(best_model, "models/toxicity_model_bn.pkl")
# NEW: save both vectorizers as a tuple so toxicity.py can rebuild the same
joblib.dump((word_vectorizer, char_vectorizer), "models/toxicity_vectorizer_bn.pkl")
joblib.dump(best_name, "models/toxicity_model_name_bn.pkl")

print("✅ Saved models/toxicity_model_bn.pkl, toxicity_vectorizer_bn.pkl, toxicity_model_name_bn.pkl")
