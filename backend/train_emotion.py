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

from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
import joblib
import os

print("🔄 Downloading dair-ai/emotion dataset...")
dataset = load_dataset("dair-ai/emotion")

train_texts = dataset["train"]["text"]
train_labels = dataset["train"]["label"]
test_texts = dataset["test"]["text"]
test_labels = dataset["test"]["label"]

# Label mapping (dair-ai/emotion label order)
LABEL_NAMES = ["sadness", "joy", "love", "anger", "fear", "surprise"]

print(f" Loaded {len(train_texts)} train, {len(test_texts)} test samples")

vectorizer = TfidfVectorizer(max_features=8000, ngram_range=(1, 2), stop_words="english")
X_train_vec = vectorizer.fit_transform(train_texts)
X_test_vec = vectorizer.transform(test_texts)

model = LogisticRegression(max_iter=1000, class_weight="balanced")
model.fit(X_train_vec, train_labels)

preds = model.predict(X_test_vec)
print(classification_report(test_labels, preds, target_names=LABEL_NAMES))

os.makedirs("models", exist_ok=True)
joblib.dump(model, "models/emotion_model.pkl")
joblib.dump(vectorizer, "models/emotion_vectorizer.pkl")
joblib.dump(LABEL_NAMES, "models/emotion_labels.pkl")
print(" Saved models/emotion_model.pkl, emotion_vectorizer.pkl, emotion_labels.pkl")
