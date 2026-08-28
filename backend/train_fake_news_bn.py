
import os
import time
import pandas as pd
import joblib

from sklearn.feature_extraction.text import TfidfVectorizer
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
DATA_DIR = "data/bangla"
TRAIN_PATH = os.path.join(DATA_DIR, "train_cleaned.csv")
VAL_PATH = os.path.join(DATA_DIR, "val_cleaned.csv")
TEST_PATH = os.path.join(DATA_DIR, "test_cleaned.csv")


def load_and_prepare(path):
    df = pd.read_csv(path)
    # Combine headline + content, same idea as the English script (title + text)
    df["content"] = (df["Headline"].fillna("") + " " + df["Content"].fillna("")).str.strip()
    df = df[df["content"].str.len() > 0].reset_index(drop=True)
    # Collapse multi-class label to binary: 3 = authentic(1), everything else = fake(0)
    df["label"] = df["Label"].apply(lambda x: 1 if x == 3 else 0)
    return df


for p in (TRAIN_PATH, VAL_PATH, TEST_PATH):
    if not os.path.exists(p):
        raise FileNotFoundError(
            f"Missing {p}. Place train_cleaned.csv, val_cleaned.csv, test_cleaned.csv "
            f"inside {DATA_DIR}/ (from BanFakeNews-2.0)."
        )

train_df = load_and_prepare(TRAIN_PATH)
val_df = load_and_prepare(VAL_PATH)
test_df = load_and_prepare(TEST_PATH)

# We use train for fitting, and merge val+test as the held-out evaluation set
# (dataset already comes pre-split, so we don't re-split ourselves)
eval_df = pd.concat([val_df, test_df], ignore_index=True)

print(f"Loaded train={len(train_df)}  eval(val+test)={len(eval_df)}")
print(f"Train label balance:\n{train_df['label'].value_counts(normalize=True)}")

X_train, y_train = train_df["content"], train_df["label"]
X_test, y_test = eval_df["content"], eval_df["label"]

# TF-IDF — no stop_words="bengali" built into sklearn, so we skip stop word removal here
vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2))
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

# Models to compare — same lineup as the English script for consistency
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

# fake_news.py needs a probability score (0-1), but some winners (e.g. LinearSVC)
# don't implement predict_proba. Wrap those with CalibratedClassifierCV so the
# saved model always exposes predict_proba, without changing which model won.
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
joblib.dump(best_model, "models/fake_news_model_bn.pkl")
joblib.dump(vectorizer, "models/fake_news_vectorizer_bn.pkl")
joblib.dump(best_name, "models/fake_news_model_name_bn.pkl")

print("✅ Saved models/fake_news_model_bn.pkl, fake_news_vectorizer_bn.pkl, fake_news_model_name_bn.pkl")
