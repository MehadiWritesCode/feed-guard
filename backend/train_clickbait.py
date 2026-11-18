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

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import joblib
import os

DATA_PATH = "data/clickbait_data.csv"

if not os.path.exists(DATA_PATH):
    raise FileNotFoundError(
        f"Place clickbait_data.csv at {DATA_PATH}. "
        "Download from: https://www.kaggle.com/datasets/amananandrai/clickbait-dataset"
    )

df = pd.read_csv(DATA_PATH)
df = df.dropna(subset=["headline", "clickbait"])

X_train, X_test, y_train, y_test = train_test_split(
    df["headline"], df["clickbait"], test_size=0.2, random_state=42
)

vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), stop_words="english")
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

model = LogisticRegression(max_iter=1000)
model.fit(X_train_vec, y_train)

print(classification_report(y_test, model.predict(X_test_vec)))

os.makedirs("models", exist_ok=True)
joblib.dump(model, "models/clickbait_model.pkl")
joblib.dump(vectorizer, "models/clickbait_vectorizer.pkl")
print("✅ Saved models/clickbait_model.pkl and models/clickbait_vectorizer.pkl")
