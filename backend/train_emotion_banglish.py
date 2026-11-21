"""Banglish (romanized Bangla) emotion model.

Dataset: "Bengali & Banglish: A Monolingual Dataset for Emotion Detection in
Linguistically Diverse Contexts" (Faisal et al., 2024, Mendeley Data V2,
DOI 10.17632/4dnrwbxt8n.2) — CC BY 4.0. Credit it in your README.

Sheet layout (from the screenshot): every row is ONE comment in 3 parallel forms
  col A = emotion label | col B = Bangla script | col C = Banglish | col D = English
We read by POSITION, so header names don't matter.

Run from backend/:
    pip install openpyxl
    python train_emotion_banglish.py data/bangla_banglish_emotion/Bengali_Banglish_80K_Dataset.xlsx
"""
import os
import sys
import joblib
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split, cross_val_predict

from models.bn_text_utils import normalize_bn_text

RANDOM_STATE = 42
LABELS = ["anger", "disgust", "fear", "joy", "sadness", "surprise"]

path = sys.argv[1] if len(sys.argv) > 1 else "data/bangla_banglish_emotion/Bengali_Banglish_80K_Dataset.xlsx"
raw = pd.read_excel(path, header=None)

# If row 0 is a header (label cell is not an emotion), drop it.
if str(raw.iloc[0, 0]).strip().lower() not in LABELS:
    raw = raw.iloc[1:]

df = pd.DataFrame({
    "label": raw.iloc[:, 0].astype(str).str.strip().str.lower(),
    "bn": raw.iloc[:, 1].astype(str),
    "text": raw.iloc[:, 2].astype(str),      # Banglish column
})
df = df[df["label"].isin(LABELS)]
df["text"] = df["text"].str.lower().apply(normalize_bn_text)
df = df[df["text"].str.len() > 2]
# Same sentence can appear many times -> drop duplicates BEFORE splitting,
# otherwise train/test leak and the F1 looks better than it is.
df = df.drop_duplicates("text").reset_index(drop=True)
print(f"{len(df)} unique Banglish rows\n{df['label'].value_counts()}\n")

# Split by ROW (never stack Bangla+Banglish before splitting: the two versions of
# one comment would land in different splits).
train, test = train_test_split(df, test_size=0.15, stratify=df["label"], random_state=RANDOM_STATE)

# Banglish spelling is not standardised (valo/bhalo/baloo) -> char n-grams matter.
word = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), sublinear_tf=True, min_df=2)
char = TfidfVectorizer(max_features=40000, ngram_range=(2, 5), analyzer="char_wb", sublinear_tf=True, min_df=2)
Xtr = hstack([word.fit_transform(train["text"]), char.fit_transform(train["text"])]).tocsr()
Xte = hstack([word.transform(test["text"]), char.transform(test["text"])]).tocsr()

model = LogisticRegression(max_iter=2000, C=3.0, class_weight="balanced")
model.fit(Xtr, train["label"])

pred = model.predict(Xte)
print(classification_report(test["label"], pred, digits=3))
print("macro-F1 (held-out rows):", round(f1_score(test["label"], pred, average="macro"), 4))

# --- Label-noise report: rows where a cross-validated model strongly disagrees
# with the given label. The sheet has visibly noisy labels; review these by hand.
cv = LogisticRegression(max_iter=1000, C=3.0, class_weight="balanced")
proba = cross_val_predict(cv, Xtr, train["label"], cv=3, method="predict_proba")
classes = sorted(train["label"].unique())
top = proba.argmax(axis=1)
conf = proba.max(axis=1)
sus = train.assign(model_says=[classes[i] for i in top], model_conf=conf.round(3))
sus = sus[(sus["model_says"] != sus["label"]) & (sus["model_conf"] >= 0.7)]
os.makedirs("data", exist_ok=True)
sus[["label", "model_says", "model_conf", "text", "bn"]].to_csv("data/suspect_labels.csv", index=False, encoding="utf-8-sig")
print(f"\n{len(sus)} suspicious labels -> data/suspect_labels.csv (review a sample by hand)")

os.makedirs("models", exist_ok=True)
joblib.dump(model, "models/emotion_model_banglish.pkl")
joblib.dump((word, char), "models/emotion_vectorizer_banglish.pkl")
joblib.dump(list(model.classes_), "models/emotion_labels_banglish.pkl")
print("Saved models/emotion_*_banglish.pkl")
