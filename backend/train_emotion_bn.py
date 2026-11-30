import os
import re
import glob
import time
from models.bn_text_utils import normalize_bn_text
import pandas as pd
import joblib

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, f1_score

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


CLEAN_DIR = "data/clean"   # age chalao: python prepare_all.py --data-dir data
_TR = os.path.join(CLEAN_DIR, "emotion_bn_train.csv")
_TE = os.path.join(CLEAN_DIR, "emotion_bn_test.csv")
for _p in (_TR, _TE):
    if not os.path.exists(_p):
        raise FileNotFoundError(f"Missing {_p}. Run: python prepare_all.py --data-dir data")


def _load_clean(path):
    d = pd.read_csv(path).dropna(subset=["content", "label"])
    d["content"] = d["content"].astype(str)
    return d.reset_index(drop=True)


train_df = _load_clean(_TR)
test_df = _load_clean(_TE)
print(f"Loaded train={len(train_df)}  test={len(test_df)}  (already cleaned + deduped + leak-free)")
print(f"Train label balance:\n{train_df['label'].value_counts(normalize=True)}")

X_train, y_train = train_df["content"], train_df["label"]
X_test, y_test = test_df["content"], test_df["label"]


from scipy.sparse import hstack

word_vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), token_pattern=r"\S+")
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

results = {}   # macro-F1 (model selection)
accs = {}      # accuracy (info only)
trained = {}

for name, model in models.items():
    t0 = time.time()
    print(f"\n🔄 Training {name}...")
    model.fit(X_train_vec, y_train)
    preds = model.predict(X_test_vec)
    acc = accuracy_score(y_test, preds)
    mf1 = f1_score(y_test, preds, average="macro", zero_division=0)
    results[name] = mf1   # imbalanced data -> select by macro-F1, NOT accuracy
    accs[name] = acc
    trained[name] = model
    print(f"===== {name} ({time.time() - t0:.1f}s) =====")
    print(f"Accuracy: {acc:.4f}   macro-F1: {mf1:.4f}")
    print(classification_report(y_test, preds, zero_division=0))   # names = sorted classes (same order as model.classes_)

print("\n===== Summary (best to worst, by macro-F1) =====")
for name, f1v in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{name:30s} macro-F1={f1v:.4f}   accuracy={accs[name]:.4f}")

best_name = max(results, key=results.get)
best_model = trained[best_name]
print(f"\n🏆 Best model: {best_name} (macro-F1={results[best_name]:.4f}, accuracy={accs[best_name]:.4f})")

# emotion.py needs predict_proba for per-emotion scores; LinearSVC doesn't have one
if not hasattr(best_model, "predict_proba"):
    print(f"\n🔧 {best_name} has no predict_proba — calibrating with CalibratedClassifierCV...")
    t0 = time.time()
    calibrated = CalibratedClassifierCV(best_model, method="sigmoid", cv=5)
    calibrated.fit(X_train_vec, y_train)
    calib_preds = calibrated.predict(X_test_vec)
    calib_acc = accuracy_score(y_test, calib_preds)
    print(f"Calibrated accuracy: {calib_acc:.4f} (uncalibrated was {accs[best_name]:.4f}) ({time.time() - t0:.1f}s)")
    best_model = calibrated

os.makedirs("models", exist_ok=True)
joblib.dump(best_model, "models/emotion_model_bn.pkl")
# Save both vectorizers as a tuple so emotion.py can rebuild the same word+char feature space
joblib.dump((word_vectorizer, char_vectorizer), "models/emotion_vectorizer_bn.pkl")
# MUST be model.classes_ (alphabetical for string labels) -- emotion.py zips these with predict_proba columns
joblib.dump(list(best_model.classes_), "models/emotion_labels_bn.pkl")
print("Saved label order:", list(best_model.classes_))
joblib.dump(best_name, "models/emotion_model_name_bn.pkl")

print("✅ Saved models/emotion_model_bn.pkl, emotion_vectorizer_bn.pkl, emotion_labels_bn.pkl, emotion_model_name_bn.pkl")
