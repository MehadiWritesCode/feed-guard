"""Banglish (romanized Bangla) toxicity model.

Dataset: "Code-mixed Chaos: Multi-labeled Banglish & Bangla Corpus for Toxicity analysis"
(Nuha, Anjum & Ullah, 2025, Mendeley Data V1, DOI 10.17632/23dp3t88vk.1) -- CC BY 4.0.
Use Banglish.xlsx (NOT Bangla.xlsx, the translated version).

LAYOUT (verified from your output): one text column + one 0/1 column PER class
(multi-label, one-hot):
  Text | Vulgar-based | Religious-Hostility | Troll-based | Insult-based | Loathe-based |
  Threat-based | Race-based | Sexual-based | Political-Chaos | Non-Toxic

Trains TWO models:
  1) binary  toxic vs non-toxic  -> toxicity_score (used for flagging)
  2) multi-label toxic TYPES     -> reason text ("Threat-based", ...)

Run from backend/:
    python train_toxicity_banglish.py data/banglish_toxicity/Banglish.xlsx
"""
import argparse
import os
import sys

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier

from models.bn_text_utils import normalize_bn_text

ap = argparse.ArgumentParser()
ap.add_argument("path", nargs="?", default="data/banglish_toxicity/Banglish.xlsx")
ap.add_argument("--text-col", help="name of the text column (default: auto)")
ap.add_argument("--nontoxic-col", help="name of the Non-Toxic column (default: auto)")
ap.add_argument("--prevalence", type=float, default=0.05,
                help="assumed share of toxic items in a REAL feed (default 0.05)")
args = ap.parse_args()

df = pd.read_excel(args.path)
print("columns:", list(df.columns), "| rows:", len(df), "\n")

# ---- find columns ------------------------------------------------------------------
text_col = args.text_col or max(
    [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])],
    key=lambda c: df[c].astype(str).str.len().mean(),
)
flag_cols = [c for c in df.columns if c != text_col and set(df[c].dropna().unique()) <= {0, 1}]
non_cols = [c for c in flag_cols if "non" in str(c).lower()]
nontox_col = args.nontoxic_col or (non_cols[0] if len(non_cols) == 1 else None)
if nontox_col is None or len(flag_cols) < 3:
    sys.exit(f"Expected a text column + several 0/1 class columns incl. a Non-Toxic one. "
             f"Found text={text_col!r}, 0/1 cols={flag_cols}. Pass --text-col / --nontoxic-col.")
type_cols = [c for c in flag_cols if c != nontox_col]
print(f"text column      : {text_col!r}")
print(f"non-toxic column : {nontox_col!r}")
print(f"toxic type cols  : {type_cols}\n")

df = df[[text_col, nontox_col] + type_cols].dropna()
df = df.rename(columns={text_col: "text"})

# Toxic = Non-Toxic is 0. Sanity-check it against the type columns.
df["toxic"] = (df[nontox_col] == 0).astype(int)
any_type = (df[type_cols].sum(axis=1) > 0).astype(int)
print("rows marked Non-Toxic AND having a toxic type :", int(((df[nontox_col] == 1) & (any_type == 1)).sum()))
print("rows marked toxic but with NO toxic type      :", int(((df["toxic"] == 1) & (any_type == 0)).sum()))
print(f"toxic share: {df['toxic'].mean():.3f}  ({int(df['toxic'].sum())} of {len(df)})")
print("rows per type:\n", df[type_cols].sum().astype(int).to_string(), "\n")

df["text"] = df["text"].astype(str).str.lower().apply(normalize_bn_text)
df = df[df["text"].str.len() > 1].drop_duplicates("text").reset_index(drop=True)
print(len(df), "unique rows after cleaning\n")

train, test = train_test_split(df, test_size=0.15, stratify=df["toxic"], random_state=42)

# Banglish spelling is not standardised -> char n-grams matter.
word = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), sublinear_tf=True, min_df=2)
char = TfidfVectorizer(max_features=40000, ngram_range=(2, 5), analyzer="char_wb", sublinear_tf=True, min_df=2)
Xtr = hstack([word.fit_transform(train["text"]), char.fit_transform(train["text"])]).tocsr()
Xte = hstack([word.transform(test["text"]), char.transform(test["text"])]).tocsr()

# ---- 1) binary toxic-vs-not --------------------------------------------------------
bin_model = LogisticRegression(max_iter=3000, C=3.0, class_weight="balanced")
bin_model.fit(Xtr, train["toxic"])
score = bin_model.predict_proba(Xte)[:, 1]
y = test["toxic"].to_numpy().astype(bool)

print("=== BINARY: toxic vs non-toxic ===")
print(classification_report(y, score >= 0.5, target_names=["non-toxic", "toxic"], digits=3))
print("ROC-AUC:", round(roc_auc_score(y, score), 4))
pi = args.prevalence
print(f"\nthreshold  recall  precision(this set, {y.mean():.0%} toxic)  precision if {pi:.0%} of a real feed is toxic")
for thr in (0.5, 0.6, 0.7, 0.8, 0.9):
    flag = score >= thr
    tp = (flag & y).sum(); fp = (flag & ~y).sum()
    tpr = tp / max(y.sum(), 1); fpr = fp / max((~y).sum(), 1)
    prec = tp / max(flag.sum(), 1)
    prec_real = tpr * pi / max(tpr * pi + fpr * (1 - pi), 1e-9)
    print(f"  {thr:.1f}      {tpr:.3f}   {prec:.3f}                              {prec_real:.3f}")
print("\nNOTE: the dataset is ~half toxic by construction; a real feed is mostly clean, so judge")
print("by the LAST column (it uses an ASSUMED prevalence, not your measured one).")

# ---- 2) multi-label types ------------------------------------------------------------
type_model = OneVsRestClassifier(LogisticRegression(max_iter=3000, C=3.0, class_weight="balanced"))
type_model.fit(Xtr, train[type_cols].to_numpy())
pred_types = type_model.predict(Xte)
print("\n=== TOXIC TYPES (multi-label, all test rows) ===")
print(classification_report(test[type_cols].to_numpy(), pred_types, target_names=type_cols, digits=3, zero_division=0))
print("macro-F1 (types):", round(f1_score(test[type_cols].to_numpy(), pred_types, average="macro", zero_division=0), 4))

os.makedirs("models", exist_ok=True)
joblib.dump(bin_model, "models/toxicity_model_banglish.pkl")
joblib.dump(type_model, "models/toxicity_types_model_banglish.pkl")
joblib.dump((word, char), "models/toxicity_vectorizer_banglish.pkl")
joblib.dump({"types": type_cols}, "models/toxicity_labels_banglish.pkl")
print("\nSaved models/toxicity_*_banglish.pkl  (overwrites the earlier, wrong files)")
