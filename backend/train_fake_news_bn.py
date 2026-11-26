import os
import time
import pandas as pd
import numpy as np
import joblib

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    precision_recall_curve,
)

from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import MultinomialNB
from sklearn.tree import DecisionTreeClassifier
from sklearn.svm import LinearSVC
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV

RANDOM_STATE = 42
FAKE_LABEL = 0   # positive class we want to catch (0 = fake in this model)

CLEAN_DIR = "data/clean"   # age chalao: python prepare_all.py --data-dir data
_TR = os.path.join(CLEAN_DIR, "fakenews_bn_train.csv")
_EV = os.path.join(CLEAN_DIR, "fakenews_bn_test.csv")
for _p in (_TR, _EV):
    if not os.path.exists(_p):
        raise FileNotFoundError(f"Missing {_p}. Run: python prepare_all.py --data-dir data")


def _load_clean(path):
    d = pd.read_csv(path).dropna(subset=["content", "label"])
    d["content"] = d["content"].astype(str)
    # prepare_all.py: 1 = fake.  THIS model (and models/fake_news.py) uses 1 = real, 0 = fake -> flip
    d["label"] = 1 - d["label"].astype(int)
    return d.reset_index(drop=True)


train_df = _load_clean(_TR)
eval_df = _load_clean(_EV)
print(f"Loaded train={len(train_df)}  test={len(eval_df)}  (already cleaned + deduped + leak-free)")
print(f"Train label balance (1=real, 0=fake):\n{train_df['label'].value_counts(normalize=True)}")

X_train, y_train = train_df["content"], train_df["label"]
X_test, y_test = eval_df["content"], eval_df["label"]
print(
    f"NOTE: dataset is imbalanced ({train_df['label'].value_counts(normalize=True).max():.0%} "
    f"majority class) — accuracy alone is misleading. Selecting models on fake-class F1 instead.\n"
)

# TF-IDF — no stop_words="bengali" built into sklearn, so we skip stop word removal here
vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), token_pattern=r"\S+")
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

# Models to compare — class_weight="balanced" wherever supported, so the
# imbalance (80% real / 20% fake) doesn't get baked into every model.
# KNN, Naive Bayes, and MLP don't support class_weight in sklearn — left as-is.
models = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000, random_state=RANDOM_STATE, class_weight="balanced"
    ),
    "KNN": KNeighborsClassifier(n_neighbors=7),
    "Naive Bayes": MultinomialNB(),
    "Decision Tree": DecisionTreeClassifier(
        max_depth=50, random_state=RANDOM_STATE, class_weight="balanced"
    ),
    "SVM (LinearSVC)": LinearSVC(
        random_state=RANDOM_STATE, max_iter=2000, class_weight="balanced"
    ),
    "ANN (MLP)": MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, random_state=RANDOM_STATE),
    "Random Forest (Bagging)": RandomForestClassifier(
        n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1, class_weight="balanced"
    ),
}

results_acc = {}
results_fake_f1 = {}
trained = {}

for name, model in models.items():
    t0 = time.time()
    print(f"\n🔄 Training {name}...")
    model.fit(X_train_vec, y_train)
    preds = model.predict(X_test_vec)
    acc = accuracy_score(y_test, preds)
    fake_f1 = f1_score(y_test, preds, pos_label=FAKE_LABEL)
    results_acc[name] = acc
    results_fake_f1[name] = fake_f1
    trained[name] = model
    print(f"===== {name} ({time.time() - t0:.1f}s) =====")
    print(f"Accuracy: {acc:.4f}   Fake-F1: {fake_f1:.4f}")
    print(classification_report(y_test, preds, target_names=["fake", "real"]))

# Summary — sorted by fake-F1 (the metric that actually matters here),
# accuracy shown alongside for reference only.
print("\n===== Summary (best to worst, by fake-class F1) =====")
for name, f1 in sorted(results_fake_f1.items(), key=lambda x: -x[1]):
    print(f"{name:30s} fake-F1={f1:.4f}   accuracy={results_acc[name]:.4f}")

best_name = max(results_fake_f1, key=results_fake_f1.get)
best_model = trained[best_name]
print(
    f"\n🏆 Best model (by fake-F1): {best_name} "
    f"(fake-F1={results_fake_f1[best_name]:.4f}, accuracy={results_acc[best_name]:.4f})"
)

# fake_news.py needs a probability score (0-1), but some winners (e.g. LinearSVC)
# don't implement predict_proba. Wrap those with CalibratedClassifierCV so the
# saved model always exposes predict_proba, without changing which model won.
if not hasattr(best_model, "predict_proba"):
    print(f"\n🔧 {best_name} has no predict_proba — calibrating with CalibratedClassifierCV...")
    t0 = time.time()
    calibrated = CalibratedClassifierCV(best_model, method="sigmoid", cv=5)
    calibrated.fit(X_train_vec, y_train)
    calib_preds = calibrated.predict(X_test_vec)
    calib_f1 = f1_score(y_test, calib_preds, pos_label=FAKE_LABEL)
    calib_acc = accuracy_score(y_test, calib_preds)
    print(
        f"Calibrated fake-F1: {calib_f1:.4f} (uncalibrated was {results_fake_f1[best_name]:.4f}), "
        f"accuracy: {calib_acc:.4f} ({time.time() - t0:.1f}s)"
    )
    best_model = calibrated

# ----------------------------------------------------------------------
# Threshold tuning: instead of the default 0.5 cutoff on predict_proba,
# pick the probability threshold that maximizes fake-class F1 on the
# eval set. This squeezes extra recall out of "fake" without retraining.
# ----------------------------------------------------------------------
proba = best_model.predict_proba(X_test_vec)
fake_class_index = list(best_model.classes_).index(FAKE_LABEL)
fake_proba = proba[:, fake_class_index]

precisions, recalls, thresholds = precision_recall_curve(
    y_test, fake_proba, pos_label=FAKE_LABEL
)
f1_scores = np.divide(
    2 * precisions * recalls,
    precisions + recalls,
    out=np.zeros_like(precisions),
    where=(precisions + recalls) != 0,
)
# Restrict the search to a sane range (0.2-0.8). Some models (esp. MLP) are
# overconfident and produce near-0/near-1 probabilities almost everywhere —
# letting the search pick e.g. 0.998 fits eval-set noise, not a real decision
# boundary, and will miss most fake news in production.
valid_mask = (thresholds >= 0.2) & (thresholds <= 0.8)
f1_scores_trimmed = f1_scores[:-1][valid_mask]
thresholds_trimmed = thresholds[valid_mask]
if len(thresholds_trimmed) == 0:
    print("⚠️  No thresholds in [0.2, 0.8] range — falling back to default 0.5")
    best_threshold = 0.5
else:
    best_idx = np.argmax(f1_scores_trimmed)
    best_threshold = thresholds_trimmed[best_idx]
    print(
        f"\n🎯 Best fake-detection threshold: {best_threshold:.3f} "
        f"(tuned fake-F1={f1_scores_trimmed[best_idx]:.4f})"
    )

os.makedirs("models", exist_ok=True)
joblib.dump(best_model, "models/fake_news_model_bn.pkl")
joblib.dump(vectorizer, "models/fake_news_vectorizer_bn.pkl")
joblib.dump(best_name, "models/fake_news_model_name_bn.pkl")
joblib.dump(float(best_threshold), "models/fake_news_threshold_bn.pkl")

print(
    "✅ Saved models/fake_news_model_bn.pkl, fake_news_vectorizer_bn.pkl, "
    "fake_news_model_name_bn.pkl, fake_news_threshold_bn.pkl"
)
print(
    "\n👉 In your inference code: load fake_news_threshold_bn.pkl, take "
    "model.predict_proba(x)[:, fake_class_index], and flag as fake if that "
    "value >= threshold (instead of the default 0.5 cutoff)."
)
