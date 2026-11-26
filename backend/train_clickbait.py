import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import joblib
import os

CLEAN_DIR = "data/clean"   # age chalao: python prepare_all.py --data-dir data
_TR = os.path.join(CLEAN_DIR, "clickbait_en_train.csv")
_TE = os.path.join(CLEAN_DIR, "clickbait_en_test.csv")
for _p in (_TR, _TE):
    if not os.path.exists(_p):
        raise FileNotFoundError(f"Missing {_p}. Run: python prepare_all.py --data-dir data")


def _load_clean(path):
    d = pd.read_csv(path).dropna(subset=["content", "label"])
    d["content"] = d["content"].astype(str)
    d["label"] = d["label"].astype(int)
    return d.reset_index(drop=True)


train_df = _load_clean(_TR)
test_df = _load_clean(_TE)
print(f"Loaded train={len(train_df)}  test={len(test_df)}  (already cleaned + deduped + leak-free)")
print(f"Train label balance:\n{train_df['label'].value_counts(normalize=True)}")

X_train, y_train = train_df["content"], train_df["label"]
X_test, y_test = test_df["content"], test_df["label"]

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
