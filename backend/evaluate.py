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

from pathlib import Path

code = r"""
FeedGuard - Full Evaluation & Graph Generator
Generates:
- Confusion Matrix
- ROC Curve (binary models)
- Precision-Recall Curve (binary models)
- Class Distribution
- Per-Class Precision / Recall / F1 chart
- Overall model comparison graphs
"""

import os
import glob

import joblib
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from scipy.sparse import hstack
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    confusion_matrix,
    ConfusionMatrixDisplay,
    roc_curve,
    auc,
    RocCurveDisplay,
    classification_report,
    precision_recall_curve,
    average_precision_score,
    PrecisionRecallDisplay,
    precision_recall_fscore_support,
    accuracy_score,
)


# ============================================================
# CONFIG
# ============================================================

RANDOM_STATE = 42
OUT_DIR = "eval_outputs"

os.makedirs(OUT_DIR, exist_ok=True)

MODEL_RESULTS = []


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def save_figure(filename):
    """Save the current matplotlib figure."""
    path = os.path.join(OUT_DIR, filename)
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  saved {path}")


def plot_cm(y_true, y_pred, class_names, title, fname, class_ids=None):
    """Generate and save a confusion matrix."""

    if class_ids is None:
        class_ids = list(range(len(class_names)))

    cm = confusion_matrix(
        y_true,
        y_pred,
        labels=class_ids
    )

    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=class_names
    )

    fig, ax = plt.subplots(figsize=(7, 6))

    disp.plot(
        cmap="Blues",
        xticks_rotation=45,
        ax=ax,
        colorbar=False
    )

    ax.set_title(f"{title} - Confusion Matrix")

    save_figure(f"{fname}_confusion_matrix.png")

    print()

    try:
        print(
            classification_report(
                y_true,
                y_pred,
                labels=class_ids,
                target_names=class_names,
                zero_division=0
            )
        )
    except Exception as exc:
        print(f"  Classification report error: {exc}")


def plot_roc(y_true, y_score, title, fname):
    """Generate and save a binary ROC curve."""

    try:
        fpr, tpr, _ = roc_curve(y_true, y_score)
        roc_auc = auc(fpr, tpr)

        fig, ax = plt.subplots(figsize=(7, 6))

        RocCurveDisplay(
            fpr=fpr,
            tpr=tpr,
            roc_auc=roc_auc
        ).plot(ax=ax)

        ax.set_title(f"{title} - ROC Curve")

        save_figure(f"{fname}_roc_curve.png")

        return roc_auc

    except Exception as exc:
        print(f"  ROC skip: {exc}")
        return None


def plot_pr_curve(y_true, y_score, title, fname):
    """Generate and save a binary Precision-Recall curve."""

    try:
        precision, recall, _ = precision_recall_curve(
            y_true,
            y_score
        )

        avg_precision = average_precision_score(
            y_true,
            y_score
        )

        fig, ax = plt.subplots(figsize=(7, 6))

        PrecisionRecallDisplay(
            precision=precision,
            recall=recall,
            average_precision=avg_precision
        ).plot(ax=ax)

        ax.set_title(f"{title} - Precision-Recall Curve")

        save_figure(f"{fname}_pr_curve.png")

        return avg_precision

    except Exception as exc:
        print(f"  PR Curve skip: {exc}")
        return None


def plot_class_distribution(
    y,
    class_names,
    title,
    fname,
    class_ids=None
):
    """Generate and save class distribution bar chart."""

    if class_ids is None:
        class_ids = list(range(len(class_names)))

    y_series = pd.Series(y)

    counts = [
        int((y_series == class_id).sum())
        for class_id in class_ids
    ]

    fig, ax = plt.subplots(figsize=(8, 5))

    bars = ax.bar(class_names, counts)

    ax.set_title(f"{title} - Class Distribution")
    ax.set_xlabel("Class")
    ax.set_ylabel("Number of Samples")

    plt.xticks(rotation=45)

    for bar, value in zip(bars, counts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            str(value),
            ha="center",
            va="bottom"
        )

    save_figure(f"{fname}_class_distribution.png")


def plot_class_metrics(
    y_true,
    y_pred,
    class_names,
    title,
    fname,
    class_ids=None
):
    """Generate and save per-class Precision, Recall and F1 chart."""

    if class_ids is None:
        class_ids = list(range(len(class_names)))

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=class_ids,
        zero_division=0
    )

    x = np.arange(len(class_names))
    width = 0.25

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.bar(
        x - width,
        precision,
        width,
        label="Precision"
    )

    ax.bar(
        x,
        recall,
        width,
        label="Recall"
    )

    ax.bar(
        x + width,
        f1,
        width,
        label="F1 Score"
    )

    ax.set_xlabel("Classes")
    ax.set_ylabel("Score")
    ax.set_title(f"{title} - Per Class Performance")

    ax.set_xticks(x)
    ax.set_xticklabels(class_names, rotation=45)

    ax.set_ylim(0, 1.05)
    ax.legend()

    save_figure(f"{fname}_class_metrics.png")


def get_score(model, X):
    """Return positive-class scores for binary ROC/PR curves."""

    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(X)

        if probabilities.ndim == 2 and probabilities.shape[1] >= 2:
            return probabilities[:, 1]

    if hasattr(model, "decision_function"):
        return model.decision_function(X)

    return None


def add_model_result(model_name, y_true, y_pred, class_ids):
    """Store metrics for final comparison graphs."""

    accuracy = accuracy_score(y_true, y_pred)

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=class_ids,
        average="macro",
        zero_division=0
    )

    MODEL_RESULTS.append(
        {
            "Model": model_name,
            "Accuracy": accuracy,
            "Precision": precision,
            "Recall": recall,
            "F1 Score": f1,
        }
    )


def evaluate_binary_model(
    model_name,
    y_true,
    y_pred,
    y_score,
    class_names,
    fname
):
    """Run all binary classification evaluations."""

    class_ids = [0, 1]

    plot_cm(
        y_true,
        y_pred,
        class_names,
        model_name,
        fname,
        class_ids
    )

    plot_class_distribution(
        y_true,
        class_names,
        model_name,
        fname,
        class_ids
    )

    plot_class_metrics(
        y_true,
        y_pred,
        class_names,
        model_name,
        fname,
        class_ids
    )

    if y_score is not None:
        plot_roc(
            y_true,
            y_score,
            model_name,
            fname
        )

        plot_pr_curve(
            y_true,
            y_score,
            model_name,
            fname
        )

    add_model_result(
        model_name,
        y_true,
        y_pred,
        class_ids
    )


def evaluate_multiclass_model(
    model_name,
    y_true,
    y_pred,
    class_names,
    fname,
    class_ids
):
    """Run all multiclass evaluations."""

    plot_cm(
        y_true,
        y_pred,
        class_names,
        model_name,
        fname,
        class_ids
    )

    plot_class_distribution(
        y_true,
        class_names,
        model_name,
        fname,
        class_ids
    )

    plot_class_metrics(
        y_true,
        y_pred,
        class_names,
        model_name,
        fname,
        class_ids
    )

    add_model_result(
        model_name,
        y_true,
        y_pred,
        class_ids
    )


# ============================================================
# BANGLA NORMALIZER
# ============================================================

try:
    from models.bn_text_utils import normalize_bn_text
except Exception as exc:
    print(f"Bangla text normalizer unavailable: {exc}")
    normalize_bn_text = None


# ============================================================
# BANGLA CSV LOADER
# ============================================================

def load_bangla_glob_csv(
    data_dir,
    text_candidates,
    label_candidates_map
):
    """Load Bangla CSV files using flexible column-name matching."""

    csv_paths = sorted(
        glob.glob(
            os.path.join(data_dir, "*.csv")
        )
    )

    if not csv_paths:
        return None

    frames = []

    for path in csv_paths:
        try:
            df = pd.read_csv(path)

            cols = {
                str(column).lower(): column
                for column in df.columns
            }

            text_col = next(
                (
                    cols[candidate]
                    for candidate in text_candidates
                    if candidate in cols
                ),
                None
            )

            if text_col is None:
                continue

            out = pd.DataFrame()

            out["content"] = (
                df[text_col]
                .astype(str)
                .str.strip()
            )

            # Binary dataset
            if isinstance(label_candidates_map, list):
                label_col = next(
                    (
                        cols[candidate]
                        for candidate in label_candidates_map
                        if candidate in cols
                    ),
                    None
                )

                if label_col is None:
                    continue

                out["label"] = pd.to_numeric(
                    df[label_col],
                    errors="coerce"
                )

            # Multiclass dataset with one-hot columns
            else:
                for name, candidates in label_candidates_map.items():
                    label_col = next(
                        (
                            cols[candidate]
                            for candidate in candidates
                            if candidate in cols
                        ),
                        None
                    )

                    if label_col is not None:
                        out[name] = pd.to_numeric(
                            df[label_col],
                            errors="coerce"
                        ).fillna(0).astype(int)
                    else:
                        out[name] = 0

            frames.append(out)

        except Exception as exc:
            print(f"  CSV skip ({path}): {exc}")

    if not frames:
        return None

    return pd.concat(
        frames,
        ignore_index=True
    )


# ============================================================
# 1. CLICKBAIT EN
# ============================================================

print("\n" + "=" * 60)
print("=== CLICKBAIT (EN) ===")
print("=" * 60)

try:
    if (
        os.path.exists("data/clickbait_data.csv")
        and os.path.exists("models/clickbait_model.pkl")
        and os.path.exists("models/clickbait_vectorizer.pkl")
    ):
        df = pd.read_csv(
            "data/clickbait_data.csv"
        ).dropna(
            subset=["headline", "clickbait"]
        )

        df["clickbait"] = df["clickbait"].astype(int)

        _, X_test, _, y_test = train_test_split(
            df["headline"],
            df["clickbait"],
            test_size=0.2,
            random_state=RANDOM_STATE,
            stratify=df["clickbait"]
        )

        model = joblib.load(
            "models/clickbait_model.pkl"
        )

        vectorizer = joblib.load(
            "models/clickbait_vectorizer.pkl"
        )

        X_test_vec = vectorizer.transform(X_test)

        y_pred = model.predict(X_test_vec)

        y_score = get_score(
            model,
            X_test_vec
        )

        evaluate_binary_model(
            "Clickbait (EN)",
            y_test,
            y_pred,
            y_score,
            ["not_clickbait", "clickbait"],
            "clickbait_en"
        )
    else:
        print("  skip: data/model/vectorizer not found")

except Exception as exc:
    print(f"  ERROR Clickbait (EN): {exc}")


# ============================================================
# 2. CLICKBAIT BN
# ============================================================

print("\n" + "=" * 60)
print("=== CLICKBAIT (BN) ===")
print("=" * 60)

try:
    if (
        normalize_bn_text is not None
        and os.path.exists("models/clickbait_model_bn.pkl")
        and os.path.exists("models/clickbait_vectorizer_bn.pkl")
    ):
        df = load_bangla_glob_csv(
            "data/bangla_clickbait",
            [
                "headline",
                "title",
                "news_title",
                "text",
                "sentence",
            ],
            [
                "label",
                "clickbait",
                "class",
                "is_clickbait",
            ]
        )

        if df is None:
            print("  skip: Bangla clickbait CSV files not found")
        else:
            df["content"] = df["content"].apply(
                normalize_bn_text
            )

            df = df[
                df["content"].str.len() > 0
            ].dropna(
                subset=["label"]
            ).reset_index(
                drop=True
            )

            df["label"] = df["label"].astype(int)

            _, test_df = train_test_split(
                df,
                test_size=0.2,
                random_state=RANDOM_STATE,
                stratify=df["label"]
            )

            model = joblib.load(
                "models/clickbait_model_bn.pkl"
            )

            word_vec, char_vec = joblib.load(
                "models/clickbait_vectorizer_bn.pkl"
            )

            X_test_vec = hstack(
                [
                    word_vec.transform(
                        test_df["content"]
                    ),
                    char_vec.transform(
                        test_df["content"]
                    ),
                ]
            ).tocsr()

            y_test = test_df["label"]
            y_pred = model.predict(X_test_vec)

            y_score = get_score(
                model,
                X_test_vec
            )

            evaluate_binary_model(
                "Clickbait (BN)",
                y_test,
                y_pred,
                y_score,
                ["not_clickbait", "clickbait"],
                "clickbait_bn"
            )
    else:
        print("  skip: model/vectorizer/normalizer not found")

except Exception as exc:
    print(f"  ERROR Clickbait (BN): {exc}")


# ============================================================
# 3. EMOTION EN
# ============================================================

print("\n" + "=" * 60)
print("=== EMOTION (EN) ===")
print("=" * 60)

try:
    if (
        os.path.exists("models/emotion_model.pkl")
        and os.path.exists("models/emotion_vectorizer.pkl")
        and os.path.exists("models/emotion_labels.pkl")
    ):
        from datasets import load_dataset

        dataset = load_dataset("dair-ai/emotion")

        test_texts = dataset["test"]["text"]
        y_test = dataset["test"]["label"]

        model = joblib.load(
            "models/emotion_model.pkl"
        )

        vectorizer = joblib.load(
            "models/emotion_vectorizer.pkl"
        )

        class_names = joblib.load(
            "models/emotion_labels.pkl"
        )

        class_ids = list(
            range(len(class_names))
        )

        X_test_vec = vectorizer.transform(
            test_texts
        )

        y_pred = model.predict(
            X_test_vec
        )

        evaluate_multiclass_model(
            "Emotion (EN)",
            y_test,
            y_pred,
            class_names,
            "emotion_en",
            class_ids
        )

        print("  multiclass ROC/PR curve skipped")
    else:
        print("  skip: model/vectorizer/labels not found")

except Exception as exc:
    print(f"  ERROR Emotion (EN): {exc}")


# ============================================================
# 4. EMOTION BN
# ============================================================

print("\n" + "=" * 60)
print("=== EMOTION (BN) ===")
print("=" * 60)

try:
    if (
        normalize_bn_text is not None
        and os.path.exists("models/emotion_model_bn.pkl")
        and os.path.exists("models/emotion_vectorizer_bn.pkl")
    ):
        LABEL_NAMES = [
            "sadness",
            "joy",
            "love",
            "anger",
            "fear",
            "surprise",
        ]

        label_map = {
            "sadness": ["sadness", "sad"],
            "joy": ["joy", "happy", "happiness"],
            "love": ["love"],
            "anger": ["anger", "angry"],
            "fear": ["fear"],
            "surprise": ["surprise", "surprised"],
        }

        df = load_bangla_glob_csv(
            "data/bangla_emotion",
            [
                "data",
                "text",
                "sentence",
                "comment",
                "comments",
            ],
            label_map
        )

        if df is None:
            print("  skip: Bangla emotion CSV files not found")
        else:
            df["content"] = df["content"].apply(
                normalize_bn_text
            )

            df = df[
                df["content"].str.len() > 0
            ].reset_index(
                drop=True
            )

            label_sum = df[LABEL_NAMES].sum(axis=1)

            df = df[
                label_sum == 1
            ].reset_index(
                drop=True
            )

            df["label_name"] = df[
                LABEL_NAMES
            ].idxmax(axis=1)

            label_to_id = {
                label: index
                for index, label in enumerate(LABEL_NAMES)
            }

            df["label"] = df[
                "label_name"
            ].map(
                label_to_id
            ).astype(int)

            _, test_df = train_test_split(
                df,
                test_size=0.2,
                random_state=RANDOM_STATE,
                stratify=df["label"]
            )

            model = joblib.load(
                "models/emotion_model_bn.pkl"
            )

            word_vec, char_vec = joblib.load(
                "models/emotion_vectorizer_bn.pkl"
            )

            X_test_vec = hstack(
                [
                    word_vec.transform(
                        test_df["content"]
                    ),
                    char_vec.transform(
                        test_df["content"]
                    ),
                ]
            ).tocsr()

            y_test = test_df["label"]

            y_pred = model.predict(
                X_test_vec
            )

            class_ids = list(
                range(len(LABEL_NAMES))
            )

            evaluate_multiclass_model(
                "Emotion (BN)",
                y_test,
                y_pred,
                LABEL_NAMES,
                "emotion_bn",
                class_ids
            )

            print("  multiclass ROC/PR curve skipped")
    else:
        print("  skip: model/vectorizer/normalizer not found")

except Exception as exc:
    print(f"  ERROR Emotion (BN): {exc}")


# ============================================================
# 5. FAKE NEWS EN
# ============================================================

print("\n" + "=" * 60)
print("=== FAKE NEWS (EN) ===")
print("=" * 60)

try:
    if (
        os.path.exists("data/english/WELFake_Dataset.csv")
        and os.path.exists("models/fake_news_model_en.pkl")
        and os.path.exists("models/fake_news_vectorizer_en.pkl")
    ):
        df = pd.read_csv(
            "data/english/WELFake_Dataset.csv"
        )

        df["content"] = (
            df["title"].fillna("")
            + " "
            + df["text"].fillna("")
        ).str.strip()

        df = df[
            df["content"].str.len() > 0
        ].reset_index(
            drop=True
        )

        df["label"] = df["label"].astype(int)

        _, X_test, _, y_test = train_test_split(
            df["content"],
            df["label"],
            test_size=0.2,
            random_state=RANDOM_STATE,
            stratify=df["label"]
        )

        model = joblib.load(
            "models/fake_news_model_en.pkl"
        )

        vectorizer = joblib.load(
            "models/fake_news_vectorizer_en.pkl"
        )

        X_test_vec = vectorizer.transform(X_test)

        y_pred = model.predict(X_test_vec)

        y_score = get_score(
            model,
            X_test_vec
        )

        evaluate_binary_model(
            "Fake News (EN)",
            y_test,
            y_pred,
            y_score,
            ["fake", "real"],
            "fake_news_en"
        )
    else:
        print("  skip: data/model/vectorizer not found")

except Exception as exc:
    print(f"  ERROR Fake News (EN): {exc}")


# ============================================================
# 6. FAKE NEWS BN
# ============================================================

print("\n" + "=" * 60)
print("=== FAKE NEWS (BN) ===")
print("=" * 60)

try:
    DATA_DIR = "data/bangla"

    VAL_PATH = os.path.join(
        DATA_DIR,
        "val_cleaned.csv"
    )

    TEST_PATH = os.path.join(
        DATA_DIR,
        "test_cleaned.csv"
    )

    if (
        os.path.exists(VAL_PATH)
        and os.path.exists(TEST_PATH)
        and os.path.exists("models/fake_news_model_bn.pkl")
        and os.path.exists("models/fake_news_vectorizer_bn.pkl")
    ):
        def load_and_prepare(path):
            d = pd.read_csv(path)

            d["content"] = (
                d["Headline"].fillna("")
                + " "
                + d["Content"].fillna("")
            ).str.strip()

            d = d[
                d["content"].str.len() > 0
            ].reset_index(
                drop=True
            )

            d["label"] = d["Label"].apply(
                lambda value: 1 if value == 3 else 0
            )

            return d

        val_df = load_and_prepare(VAL_PATH)
        test_df = load_and_prepare(TEST_PATH)

        eval_df = pd.concat(
            [val_df, test_df],
            ignore_index=True
        )

        model = joblib.load(
            "models/fake_news_model_bn.pkl"
        )

        vectorizer = joblib.load(
            "models/fake_news_vectorizer_bn.pkl"
        )

        X_test_vec = vectorizer.transform(
            eval_df["content"]
        )

        y_test = eval_df["label"]

        y_pred = model.predict(
            X_test_vec
        )

        y_score = get_score(
            model,
            X_test_vec
        )

        evaluate_binary_model(
            "Fake News (BN)",
            y_test,
            y_pred,
            y_score,
            ["fake", "real"],
            "fake_news_bn"
        )
    else:
        print("  skip: data/model/vectorizer not found")

except Exception as exc:
    print(f"  ERROR Fake News (BN): {exc}")


# ============================================================
# FINAL MODEL PERFORMANCE COMPARISON
# ============================================================

print("\n" + "=" * 60)
print("=== OVERALL MODEL PERFORMANCE ===")
print("=" * 60)

if MODEL_RESULTS:
    results_df = pd.DataFrame(MODEL_RESULTS)

    print()
    print(results_df.to_string(index=False))

    csv_path = os.path.join(
        OUT_DIR,
        "model_performance_summary.csv"
    )

    results_df.to_csv(
        csv_path,
        index=False
    )

    print(f"\n  saved {csv_path}")

    # Accuracy comparison
    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        results_df["Model"],
        results_df["Accuracy"]
    )

    ax.set_title(
        "FeedGuard - Model Accuracy Comparison"
    )

    ax.set_ylabel("Accuracy")
    ax.set_ylim(0, 1.05)

    plt.xticks(
        rotation=30,
        ha="right"
    )

    for bar, value in zip(
        bars,
        results_df["Accuracy"]
    ):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.3f}",
            ha="center",
            va="bottom"
        )

    save_figure(
        "model_accuracy_comparison.png"
    )

    # F1 comparison
    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        results_df["Model"],
        results_df["F1 Score"]
    )

    ax.set_title(
        "FeedGuard - Model F1 Score Comparison"
    )

    ax.set_ylabel("Macro F1 Score")
    ax.set_ylim(0, 1.05)

    plt.xticks(
        rotation=30,
        ha="right"
    )

    for bar, value in zip(
        bars,
        results_df["F1 Score"]
    ):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.3f}",
            ha="center",
            va="bottom"
        )

    save_figure(
        "model_f1_comparison.png"
    )

    # Combined overall comparison
    metrics = [
        "Accuracy",
        "Precision",
        "Recall",
        "F1 Score",
    ]

    x = np.arange(len(results_df))
    width = 0.2

    fig, ax = plt.subplots(figsize=(14, 7))

    for index, metric in enumerate(metrics):
        offset = (index - 1.5) * width

        ax.bar(
            x + offset,
            results_df[metric],
            width,
            label=metric
        )

    ax.set_title(
        "FeedGuard - Overall Model Performance"
    )

    ax.set_xlabel("Models")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.05)

    ax.set_xticks(x)

    ax.set_xticklabels(
        results_df["Model"],
        rotation=30,
        ha="right"
    )

    ax.legend()

    save_figure(
        "overall_model_performance_comparison.png"
    )

else:
    print("  No successful evaluations found.")


# ============================================================
# FINISHED
# ============================================================

print("\n" + "=" * 60)
print("EVALUATION FINISHED")
print("=" * 60)

print(f"\nAll graphs saved in: {OUT_DIR}/")

print("\nGenerated:")
print("- Confusion Matrix")
print("- ROC Curve (Binary Models)")
print("- Precision-Recall Curve (Binary Models)")
print("- Class Distribution")
print("- Per-Class Precision / Recall / F1")
print("- Model Accuracy Comparison")
print("- Model F1 Comparison")
print("- Overall Performance Comparison")


path = Path("/mnt/data/evaluate.py")
path.write_text(code, encoding="utf-8")

# Validate syntax before giving the file to the user.
compile(code, str(path), "exec")

print(f"Created and syntax-validated: {path}")
