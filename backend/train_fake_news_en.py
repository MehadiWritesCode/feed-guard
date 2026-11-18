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
import time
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
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV

RANDOM_STATE = 42
DATA_PATH = "data/english/WELFake_Dataset.csv"

if not os.path.exists(DATA_PATH):
    raise FileNotFoundError(
        f"Missing {DATA_PATH}. Place WELFake_Dataset.csv inside data/english/ "
        "(download from https://zenodo.org/record/4561253)."
    )

df = pd.read_csv(DATA_PATH)

# WELFake columns: unnamed index, title, text, label (0=fake, 1=real)
df["content"] = (df["title"].fillna("") + " " + df["text"].fillna("")).str.strip()
df = df[df["content"].str.len() > 0].reset_index(drop=True)
df["label"] = df["label"].astype(int)

print(f"Loaded {len(df)} articles")
print(f"Label balance:\n{df['label'].value_counts(normalize=True)}")

# WELFake is not pre-split, so we split it ourselves (same 80/20 as the old script)
X_train, X_test, y_train, y_test = train_test_split(
    df["content"], df["label"], test_size=0.2,
    random_state=RANDOM_STATE, stratify=df["label"]
)

vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), stop_words="english")
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

# Models to compare — same lineup as the Bangla script for consistency
models = {
    "Logistic Regression": LogisticRegression(max_iter=1000, random_state=RANDOM_STATE),
    "KNN": KNeighborsClassifier(n_neighbors=7),
    "Naive Bayes": MultinomialNB(),
    "Decision Tree": DecisionTreeClassifier(max_depth=50, random_state=RANDOM_STATE),
    "SVM (LinearSVC)": LinearSVC(random_state=RANDOM_STATE, max_iter=2000),
    "ANN (MLP)": MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, random_state=RANDOM_STATE),
    "Random Forest (Bagging)": RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1),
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
    print(classification_report(y_test, preds, target_names=["fake", "real"]))

# Pick best model and save
print("\n===== Summary (best to worst) =====")
for name, acc in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} {acc:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} ({results[best_name]:.4f} accuracy)")

# fake_news.py needs a probability score (0-1). Calibrate if the winner
# doesn't natively support predict_proba (e.g. LinearSVC).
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
joblib.dump(best_model, "models/fake_news_model_en.pkl")
joblib.dump(vectorizer, "models/fake_news_vectorizer_en.pkl")
joblib.dump(best_name, "models/fake_news_model_name_en.pkl")

print("✅ Saved models/fake_news_model_en.pkl, fake_news_vectorizer_en.pkl, fake_news_model_name_en.pkl")
