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

"""
train_fake_news.py
Trains a Fake News detector for FeedGuard.
Dataset: Kaggle "Fake and Real News Dataset" -> https://www.kaggle.com/datasets/clmentbisaillon/fake-and-real-news-dataset
Put Fake.csv and True.csv in backend/data/, then run: python train_fake_news.py
"""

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

RANDOM_STATE = 42
FAKE_PATH = "data/Fake.csv"
TRUE_PATH = "data/True.csv"

# Load + label data
if not (os.path.exists(FAKE_PATH) and os.path.exists(TRUE_PATH)):
    raise FileNotFoundError(
        f"Place Fake.csv and True.csv inside {os.path.dirname(FAKE_PATH)}/. "
        "Download from: https://www.kaggle.com/datasets/clmentbisaillon/fake-and-real-news-dataset"
    )

fake_df = pd.read_csv(FAKE_PATH)
true_df = pd.read_csv(TRUE_PATH)

fake_df["label"] = 1  # fake
true_df["label"] = 0  # real

df = pd.concat([fake_df, true_df], ignore_index=True)

df["content"] = (df["title"].fillna("") + " " + df["text"].fillna("")).str.strip()  # combine title + text
df = df[df["content"].str.len() > 0].reset_index(drop=True)

print(f"Loaded {len(df)} articles ({fake_df.shape[0]} fake, {true_df.shape[0]} real)")

# Train/test split + TF-IDF
X_train, X_test, y_train, y_test = train_test_split(
    df["content"], df["label"], test_size=0.2,
    random_state=RANDOM_STATE, stratify=df["label"]
)

vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), stop_words="english")
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

# Models to compare
models = {
    "Logistic Regression": LogisticRegression(max_iter=1000, random_state=RANDOM_STATE),
    "KNN": KNeighborsClassifier(n_neighbors=7),
    "Naive Bayes": MultinomialNB(),  # MultinomialNB, not GaussianNB -- fits TF-IDF's non-negative features
    "Decision Tree": DecisionTreeClassifier(max_depth=50, random_state=RANDOM_STATE),
    "SVM (LinearSVC)": LinearSVC(random_state=RANDOM_STATE, max_iter=2000),  # LinearSVC -- kernel SVC too slow on sparse TF-IDF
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
    print(classification_report(y_test, preds, target_names=["real", "fake"]))

# Pick best model and save
print("\n===== Summary (best to worst) =====")
for name, acc in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} {acc:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} ({results[best_name]:.4f} accuracy)")

os.makedirs("models", exist_ok=True)
joblib.dump(best_model, "models/fake_news_model.pkl")
joblib.dump(vectorizer, "models/fake_news_vectorizer.pkl")
joblib.dump(best_name, "models/fake_news_model_name.pkl")

print("✅ Saved models/fake_news_model.pkl, fake_news_vectorizer.pkl, fake_news_model_name.pkl")
