import argparse
import json
import re
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.model_selection import train_test_split
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_recall_curve, precision_recall_fscore_support, roc_auc_score,
                             roc_curve)

warnings.filterwarnings("ignore")
CLEAN_DIR, MODELS_DIR = Path("data/clean"), Path("models")

CONFIGS = {
    "fake_news_en": dict(title="English Fake News", dataset="fakenews_en", model="fake_news_model_en.pkl",
                         name_file="fake_news_model_name_en.pkl", vec="fake_news_vectorizer_en.pkl",
                         kind="binary", positive="fake", pos_class=0, deployed=0.80),
    "fake_news_bn": dict(title="Bangla Fake News", dataset="fakenews_bn", model="fake_news_model_bn.pkl",
                         name_file="fake_news_model_name_bn.pkl", vec="fake_news_vectorizer_bn.pkl",
                         kind="binary", positive="fake", pos_class=0, deployed=0.80,
                         tuned_file="fake_news_threshold_bn.pkl"),
    "clickbait_en": dict(title="English Clickbait", dataset="clickbait_en", model="clickbait_model.pkl",
                         vec="clickbait_vectorizer.pkl", kind="binary", positive="clickbait",
                         pos_class=1, deployed=0.80),
    "clickbait_bn": dict(title="Bangla Clickbait", dataset="clickbait_bn", model="clickbait_model_bn.pkl",
                         name_file="clickbait_model_name_bn.pkl", vec="clickbait_vectorizer_bn.pkl",
                         kind="binary", positive="clickbait", pos_class=1, deployed=0.80),
    "hate_bn": dict(title="Bangla Hate Speech", dataset="hate_bn", model="toxicity_model_bn.pkl",
                    name_file="toxicity_model_name_bn.pkl", vec="toxicity_vectorizer_bn.pkl",
                    kind="binary", positive="hate", pos_class=1, deployed=0.70),
    "toxicity_banglish": dict(title="Banglish Toxicity", loader="tox_banglish", model="toxicity_model_banglish.pkl",
                              vec="toxicity_vectorizer_banglish.pkl", labels_file="toxicity_labels_banglish.pkl",
                              types_model="toxicity_types_model_banglish.pkl",
                              kind="binary", positive="toxic", pos_class=1, deployed=0.70),
    "emotion_banglish": dict(title="Banglish Emotion", loader="emo_banglish", model="emotion_model_banglish.pkl",
                             vec="emotion_vectorizer_banglish.pkl", labels_file="emotion_labels_banglish.pkl",
                             kind="multiclass"),
    "emotion_bn": dict(title="Bangla Emotion", dataset="emotion_bn", model="emotion_model_bn.pkl",
                       name_file="emotion_model_name_bn.pkl", vec="emotion_vectorizer_bn.pkl",
                       labels_file="emotion_labels_bn.pkl", kind="multiclass"),
}

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10, "axes.titlesize": 12,
    "axes.titleweight": "bold", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25,
})
POS, NEG, NEU, ACC = "#d1495b", "#2e86ab", "#6c757d", "#edae49"



_L_URL = re.compile(r"(https?://\S+|www\.\S+)")
_L_PUNCT = re.compile(r"[^\w\s\u0980-\u09FF]")
_L_REP = re.compile(r"(.)\1{2,}")
_L_SPACE = re.compile(r"\s+")


def legacy_normalize(text):
    t = unicodedata.normalize("NFC", str(text))
    t = _L_URL.sub(" ", t)
    t = _L_PUNCT.sub(" ", t)
    t = _L_REP.sub(r"\1\1", t)
    return _L_SPACE.sub(" ", t).strip()


def get_normalizer(which):
    if which == "current":
        from models.bn_text_utils import normalize_bn_text
        return normalize_bn_text
    return legacy_normalize


def load_tox_banglish(cfg, norm):
    p = Path("data/banglish_toxicity/Banglish.xlsx")
    if not p.exists():
        raise FileNotFoundError(p)
    raw = pd.read_excel(p)
    types = joblib.load(MODELS_DIR / cfg["labels_file"])["types"]
    d = raw[["Text", "Non-Toxic"] + types].dropna().rename(columns={"Text": "text"})
    d["label"] = (d["Non-Toxic"] == 0).astype(int)
    d["content"] = d["text"].astype(str).str.lower().apply(norm)
    d = d[d["content"].str.len() > 1].drop_duplicates("content").reset_index(drop=True)
    _, test = train_test_split(d, test_size=0.15, stratify=d["label"], random_state=42)
    return test.reset_index(drop=True), types


def load_emo_banglish(cfg, norm):
    p = Path("data/bangla_banglish_emotion/Bengali_Banglish_80K_Dataset.xlsx")
    if not p.exists():
        raise FileNotFoundError(p)
    labs = ["anger", "disgust", "fear", "joy", "sadness", "surprise"]
    raw = pd.read_excel(p, header=None)
    if str(raw.iloc[0, 0]).strip().lower() not in labs:
        raw = raw.iloc[1:]
    d = pd.DataFrame({"label": raw.iloc[:, 0].astype(str).str.strip().str.lower(),
                      "text": raw.iloc[:, 2].astype(str)})
    d = d[d["label"].isin(labs)]
    d["content"] = d["text"].str.lower().apply(norm)
    d = d[d["content"].str.len() > 2].drop_duplicates("content").reset_index(drop=True)
    _, test = train_test_split(d, test_size=0.15, stratify=d["label"], random_state=42)
    return test.reset_index(drop=True), None


LOADERS = {"tox_banglish": load_tox_banglish, "emo_banglish": load_emo_banglish}


# ---------------------------------------------------------------- helpers
def featurize(vec, texts):
    if isinstance(vec, (tuple, list)):
        return hstack([v.transform(texts) for v in vec]).tocsr()
    return vec.transform(texts)


def save(fig, out, name):
    fig.tight_layout()
    fig.savefig(out / name, bbox_inches="tight")
    plt.close(fig)


def load_optional(fname):
    p = MODELS_DIR / fname if fname else None
    return joblib.load(p) if p and p.exists() else None


def plot_cm(cm, names, title, out, fname, normalized=False):
    fig, ax = plt.subplots(figsize=(max(4.5, 0.9 * len(names) + 2.5),) * 2)
    data = cm / cm.sum(axis=1, keepdims=True) if normalized else cm
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=1 if normalized else None)
    ax.grid(False)
    ax.set_xticks(range(len(names)), names, rotation=35, ha="right")
    ax.set_yticks(range(len(names)), names)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    thr = data.max() / 2
    for i in range(len(names)):
        for j in range(len(names)):
            txt = f"{data[i, j]:.0%}" if normalized else f"{cm[i, j]:,}"
            ax.text(j, i, txt, ha="center", va="center", color="white" if data[i, j] > thr else "black")
    ax.set_title(title + (" (row-normalized)" if normalized else ""))
    fig.colorbar(im, fraction=0.046, pad=0.04)
    save(fig, out, fname)


def plot_class_metrics(names, p, r, f, support, title, out, fname="class_metrics.png"):
    x, w = np.arange(len(names)), 0.26
    fig, ax = plt.subplots(figsize=(max(6, 1.2 * len(names) + 3), 4.2))
    for k, (vals, lab, col) in enumerate([(p, "Precision", NEG), (r, "Recall", ACC), (f, "F1", POS)]):
        bars = ax.bar(x + (k - 1) * w, vals, w, label=lab, color=col)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x, [f"{n}\n(n={s:,})" for n, s in zip(names, support)])
    ax.set_ylim(0, 1.12)
    ax.set_title(title)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    save(fig, out, fname)


def plot_by_length(words, correct, title, out):
    edges, labels = [0, 3, 5, 10, 20, 50, 10 ** 6], ["1-3", "4-5", "6-10", "11-20", "21-50", "50+"]
    b = pd.cut(words, edges, labels=labels)
    df = pd.DataFrame({"b": b, "ok": correct})
    g = df.groupby("b", observed=False).ok.agg(["mean", "count"]).reindex(labels)
    fig, ax = plt.subplots(figsize=(7, 4))
    cols = [NEG if n >= 30 else "#c9d3dc" for n in g["count"].fillna(0)]
    ax.bar(labels, g["mean"].fillna(0), color=cols)
    for i, (m, n) in enumerate(zip(g["mean"], g["count"])):
        if n > 0:
            ax.text(i, (m if m == m else 0) + 0.015, f"{m:.2f}\nn={int(n):,}" + ("*" if n < 30 else ""),
                    ha="center", fontsize=8)
    ax.axhline(correct.mean(), color=POS, ls="--", lw=1, label=f"overall {correct.mean():.2f}")
    ax.set_ylim(0, 1.18)
    ax.set_xlabel("Words in text")
    ax.set_ylabel("Accuracy")
    ax.set_title(title + " - accuracy by text length")
    ax.legend(frameon=False, loc="lower right")
    ax.text(0, -0.28, "* fewer than 30 samples, treat with caution", transform=ax.transAxes, fontsize=8, color=NEU)
    save(fig, out, "accuracy_by_length.png")
    return {str(k): {"accuracy": None if v["mean"] != v["mean"] else round(float(v["mean"]), 4),
                     "n": int(v["count"])} for k, v in g.iterrows()}


def top_features(model, vec, class_names, out, k=25):

    if not hasattr(model, "coef_"):
        return False
    if isinstance(vec, (tuple, list)):
        names = list(vec[0].get_feature_names_out())
        n_word = len(names)
    else:
        names = list(vec.get_feature_names_out())
        n_word = len(names)
    coef = np.atleast_2d(model.coef_)[:, :n_word]
    rows = []
    if coef.shape[0] == 1:          # binary: positive = classes_[1]
        order = np.argsort(coef[0])
        for i in order[::-1][:k]:
            rows.append((class_names[1], names[i], round(float(coef[0, i]), 4)))
        for i in order[:k]:
            rows.append((class_names[0], names[i], round(float(coef[0, i]), 4)))
    else:
        for c in range(coef.shape[0]):
            for i in np.argsort(coef[c])[::-1][:k]:
                rows.append((class_names[c], names[i], round(float(coef[c, i]), 4)))
    pd.DataFrame(rows, columns=["class", "feature", "weight"]).to_csv(out / "top_features.csv",
                                                                       index=False, encoding="utf-8-sig")
    return True


# ---------------------------------------------------------------- binary
def run_binary(key, cfg, model, vec, test, out):
    X = featurize(vec, test["content"].astype(str))
    classes = list(model.classes_)
    if hasattr(model, "predict_proba"):
        s = model.predict_proba(X)[:, classes.index(cfg["pos_class"])]
    else:
        s = 1 / (1 + np.exp(-model.decision_function(X)))
    y = test["label"].astype(int).values                       # clean convention: 1 = positive
    pos, neg_name = cfg["positive"], "not_" + cfg["positive"]
    auc = roc_auc_score(y, s)
    if auc < 0.5:
        print(f"   ⚠️  AUC={auc:.2f} < 0.5 -- label উল্টো হতে পারে (model_pos_class ঠিক আছে কিনা দেখো)")
    dep = cfg["deployed"]
    tuned = load_optional(cfg.get("tuned_file"))
    pred = (s >= 0.5).astype(int)
    pdep = (s >= dep).astype(int)
    title = cfg["title"]

    plot_cm(confusion_matrix(y, pred), [neg_name, pos], f"{title} - confusion matrix", out, "confusion_matrix.png")
    plot_cm(confusion_matrix(y, pred), [neg_name, pos], f"{title} - confusion matrix", out,
            "confusion_matrix_normalized.png", normalized=True)

    # ROC
    fpr, tpr, _ = roc_curve(y, s)
    fig, ax = plt.subplots(figsize=(5.2, 5))
    ax.plot(fpr, tpr, color=POS, lw=2, label=f"AUC = {auc:.3f}")
    ax.plot([0, 1], [0, 1], color=NEU, ls="--", lw=1)
    for t, col, lab in [(0.5, NEG, "0.50"), (dep, ACC, f"deployed {dep:.2f}")]:
        m = s >= t
        ax.scatter((m & (y == 0)).sum() / (y == 0).sum(), (m & (y == 1)).sum() / (y == 1).sum(),
                   s=60, color=col, zorder=5, label=f"threshold {lab}")
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title(f"{title} - ROC curve")
    ax.legend(frameon=False, loc="lower right")
    save(fig, out, "roc_curve.png")

    # PR
    pr, rc, _ = precision_recall_curve(y, s)
    ap = average_precision_score(y, s)
    fig, ax = plt.subplots(figsize=(5.2, 5))
    ax.plot(rc, pr, color=POS, lw=2, label=f"AP = {ap:.3f}")
    ax.axhline(y.mean(), color=NEU, ls="--", lw=1, label=f"baseline {y.mean():.2f}")
    for t, col, lab in [(0.5, NEG, "0.50"), (dep, ACC, f"deployed {dep:.2f}")]:
        m = s >= t
        if m.sum():
            ax.scatter((m & (y == 1)).sum() / (y == 1).sum(), (m & (y == 1)).sum() / m.sum(),
                       s=60, color=col, zorder=5, label=f"threshold {lab}")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_ylim(0, 1.03)
    ax.set_title(f"{title} - precision-recall curve")
    ax.legend(frameon=False, loc="lower left")
    save(fig, out, "pr_curve.png")

    # score distribution
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.linspace(0, 1, 41)
    ax.hist(s[y == 0], bins, alpha=0.65, color=NEG, label=f"actual {neg_name}")
    ax.hist(s[y == 1], bins, alpha=0.65, color=POS, label=f"actual {pos}")
    ax.axvline(0.5, color="black", ls=":", lw=1, label="0.50")
    ax.axvline(dep, color=ACC, ls="--", lw=2, label=f"deployed {dep:.2f}")
    ax.set_xlabel(f"Model score (probability of '{pos}')")
    ax.set_ylabel("Number of test samples")
    ax.set_title(f"{title} - score distribution")
    ax.legend(frameon=False)
    save(fig, out, "score_distribution.png")

    # threshold analysis
    ts = np.linspace(0.05, 0.95, 91)
    P, R, F = [], [], []
    for t in ts:
        m = s >= t
        tp = (m & (y == 1)).sum()
        p_ = tp / m.sum() if m.sum() else np.nan
        r_ = tp / (y == 1).sum()
        P.append(p_)
        R.append(r_)
        F.append(2 * p_ * r_ / (p_ + r_) if p_ == p_ and (p_ + r_) > 0 else np.nan)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(ts, P, color=NEG, lw=2, label="Precision")
    ax.plot(ts, R, color=ACC, lw=2, label="Recall")
    ax.plot(ts, F, color=POS, lw=2, label="F1")
    ax.axvline(dep, color="black", ls="--", lw=1.5, label=f"deployed {dep:.2f}")
    if tuned is not None:
        ax.axvline(float(tuned), color=NEU, ls=":", lw=2, label=f"tuned {float(tuned):.3f}")
    ax.set_xlabel("Flag threshold")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.03)
    ax.set_title(f"{title} - threshold analysis (positive = {pos})")
    ax.legend(frameon=False, ncol=3, loc="lower center")
    save(fig, out, "threshold_analysis.png")

    # per-class metrics
    p_, r_, f_, sup = precision_recall_fscore_support(y, pred, labels=[0, 1], zero_division=0)
    plot_class_metrics([neg_name, pos], p_, r_, f_, sup, f"{title} - per-class metrics (threshold 0.50)", out)

    by_len = plot_by_length(test["content"].astype(str).str.split().str.len().values,
                            pred == y, title, out)
    has_feat = top_features(model, vec, [neg_name, pos], out)

    tp = int(((pdep == 1) & (y == 1)).sum())
    return dict(
        task="binary", positive_class=pos, n_test=int(len(y)), prevalence=round(float(y.mean()), 4),
        at_threshold_0_5=dict(accuracy=round(accuracy_score(y, pred), 4), precision=round(float(p_[1]), 4),
                              recall=round(float(r_[1]), 4), f1=round(float(f_[1]), 4),
                              macro_f1=round(f1_score(y, pred, average="macro"), 4)),
        at_deployed_threshold=dict(threshold=dep, flagged_rate=round(float(pdep.mean()), 4),
                                   precision=round(tp / max(pdep.sum(), 1), 4),
                                   recall=round(tp / max((y == 1).sum(), 1), 4)),
        roc_auc=round(float(auc), 4), pr_auc=round(float(ap), 4),
        tuned_threshold=None if tuned is None else round(float(tuned), 4),
        accuracy_by_length=by_len, top_features_csv=has_feat,
    )


# ---------------------------------------------------------------- toxic types (multi-label)
def run_types(cfg, vec, test, types, out):
    tm = MODELS_DIR / cfg["types_model"]
    if not tm.exists() or not types:
        return None
    model = joblib.load(tm)
    X = featurize(vec, test["content"].astype(str))
    Y = test[types].to_numpy()
    P = model.predict(X)
    p_, r_, f_, sup = precision_recall_fscore_support(Y, P, zero_division=0)
    plot_class_metrics(types, p_, r_, f_, sup, f"{cfg['title']} - toxic types (multi-label)", out,
                       fname="types_class_metrics.png")
    n = len(types)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(3.2 * cols, 3.1 * rows))
    for ax, k in zip(np.atleast_1d(axes).ravel(), range(n)):
        cm = confusion_matrix(Y[:, k], P[:, k], labels=[0, 1])
        ax.imshow(cm, cmap="Blues")
        ax.grid(False)
        ax.set_xticks([0, 1], ["no", "yes"])
        ax.set_yticks([0, 1], ["no", "yes"])
        ax.set_title(types[k], fontsize=9)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{cm[i, j]:,}", ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=9)
    for ax in np.atleast_1d(axes).ravel()[n:]:
        ax.axis("off")
    fig.suptitle(f"{cfg['title']} - confusion matrix per toxic type (actual rows, predicted columns)",
                 fontweight="bold")
    save(fig, out, "types_confusion_matrices.png")
    return dict(macro_f1=round(float(f1_score(Y, P, average="macro", zero_division=0)), 4),
                per_type={t: dict(precision=round(float(a), 4), recall=round(float(b), 4),
                                  f1=round(float(c), 4), support=int(d))
                          for t, a, b, c, d in zip(types, p_, r_, f_, sup)})


# ---------------------------------------------------------------- multiclass
def run_multiclass(key, cfg, model, vec, test, out):
    X = featurize(vec, test["content"].astype(str))
    classes = list(model.classes_)
    saved = load_optional(cfg.get("labels_file"))
    display = list(saved) if saved is not None else classes
    nmap = dict(zip(classes, display))
    print("   class -> label:", nmap)
    lab = test["label"].astype(str) if all(isinstance(k, str) for k in nmap) else test["label"]
    y = lab.map(nmap).values
    pred_raw = model.predict(X)
    pred = pd.Series(pred_raw).map(nmap).values
    order = sorted(display)
    title = cfg["title"]

    cm = confusion_matrix(y, pred, labels=order)
    plot_cm(cm, order, f"{title} - confusion matrix", out, "confusion_matrix.png")
    plot_cm(cm, order, f"{title} - confusion matrix", out, "confusion_matrix_normalized.png", normalized=True)

    p_, r_, f_, sup = precision_recall_fscore_support(y, pred, labels=order, zero_division=0)
    plot_class_metrics(order, p_, r_, f_, sup, f"{title} - per-class metrics", out)

    aucs = {}
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)
        fig, ax = plt.subplots(figsize=(5.8, 5))
        for c in sorted(classes, key=lambda c: nmap[c]):
            nm = nmap[c]
            yy = (y == nm).astype(int)
            sc = proba[:, classes.index(c)]
            fpr, tpr, _ = roc_curve(yy, sc)
            aucs[nm] = float(roc_auc_score(yy, sc))
            ax.plot(fpr, tpr, lw=1.8, label=f"{nm} (AUC {aucs[nm]:.2f})")
        ax.plot([0, 1], [0, 1], color=NEU, ls="--", lw=1)
        ax.set_xlabel("False positive rate")
        ax.set_ylabel("True positive rate")
        ax.set_title(f"{title} - ROC (one-vs-rest)")
        ax.legend(frameon=False, loc="lower right", fontsize=8)
        save(fig, out, "roc_curve.png")

        conf = proba.max(axis=1)
        ok = pred == y
        fig, ax = plt.subplots(figsize=(7, 4))
        bins = np.linspace(conf.min(), 1, 31)
        ax.hist(conf[ok], bins, alpha=0.65, color=NEG, label=f"correct (n={ok.sum():,})")
        ax.hist(conf[~ok], bins, alpha=0.65, color=POS, label=f"wrong (n={(~ok).sum():,})")
        ax.set_xlabel("Model confidence (highest class probability)")
        ax.set_ylabel("Number of test samples")
        ax.set_title(f"{title} - confidence: correct vs wrong")
        ax.legend(frameon=False)
        save(fig, out, "confidence_distribution.png")

    by_len = plot_by_length(test["content"].astype(str).str.split().str.len().values, pred == y, title, out)
    has_feat = top_features(model, vec, display, out, k=15)
    return dict(
        task="multiclass", classes=order, n_test=int(len(y)), label_map=nmap,
        at_threshold_0_5=dict(accuracy=round(accuracy_score(y, pred), 4),
                              macro_f1=round(f1_score(y, pred, average="macro"), 4),
                              weighted_f1=round(f1_score(y, pred, average="weighted"), 4)),
        per_class={c: dict(precision=round(float(a), 4), recall=round(float(b), 4), f1=round(float(d), 4),
                           support=int(e)) for c, a, b, d, e in zip(order, p_, r_, f_, sup)},
        roc_auc_ovr=aucs, accuracy_by_length=by_len, top_features_csv=has_feat,
    )


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="../Z_DOCS/figures")
    ap.add_argument("--banglish-normalizer", choices=["legacy", "current"], default="legacy",
                    help="Banglish মডেল পুরনো normalizer দিয়ে train হয়েছিল -> legacy (default). "
                         "নতুন কোডে retrain করলে current দাও।")
    a = ap.parse_args()
    todo = [x.strip() for x in a.only.split(",") if x.strip()] or list(CONFIGS)
    bad = [x for x in todo if x not in CONFIGS]
    if bad:
        raise SystemExit(f"অচেনা মডেল: {bad}. সঠিক: {list(CONFIGS)}")

    root = Path(a.out) / "02_models"
    summary = []
    for key in todo:
        cfg = CONFIGS[key]
        print(f"\n=== {key} ({cfg['title']})")
        try:
            types = None
            if "loader" in cfg:
                test, types = LOADERS[cfg["loader"]](cfg, get_normalizer(a.banglish_normalizer))
                print(f"   test সেট পুনর্গঠিত: {len(test):,} row (normalizer={a.banglish_normalizer})")
            else:
                tp = CLEAN_DIR / f"{cfg['dataset']}_test.csv"
                if not tp.exists():
                    print(f"   SKIP: {tp} নেই -- আগে prepare_all.py চালাও")
                    continue
                test = pd.read_csv(tp).dropna(subset=["content", "label"])
            if not (MODELS_DIR / cfg["model"]).exists():
                print(f"   SKIP: models/{cfg['model']} নেই")
                continue
            model = joblib.load(MODELS_DIR / cfg["model"])
            vec = joblib.load(MODELS_DIR / cfg["vec"])
            out = root / key
            out.mkdir(parents=True, exist_ok=True)
            algo = load_optional(cfg.get("name_file")) or type(model).__name__
            res = (run_binary if cfg["kind"] == "binary" else run_multiclass)(key, cfg, model, vec, test, out)
            if types:
                res["toxic_types"] = run_types(cfg, vec, test, types, out)
            res.update(model=key, title=cfg["title"], algorithm=str(algo),
                       generated=datetime.now().strftime("%Y-%m-%d %H:%M"))
            (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            m = res["at_threshold_0_5"]
            summary.append(dict(model=key, title=cfg["title"], algorithm=str(algo), task=res["task"],
                                n_test=res["n_test"], accuracy=m["accuracy"], macro_f1=m["macro_f1"],
                                precision=m.get("precision"), recall=m.get("recall"), f1=m.get("f1"),
                                roc_auc=res.get("roc_auc")))
            print(f"   ✅ {algo}: accuracy={m['accuracy']}  macro-F1={m['macro_f1']}  -> {out}")
        except FileNotFoundError as e:
            print(f"   SKIP: ফাইল নেই -- {e}")
        except Exception as e:
            print(f"   ❌ ERROR: {e!r}")

    if summary:
        root.mkdir(parents=True, exist_ok=True)
        path = root / "_summary.csv"
        new = pd.DataFrame(summary)
        if path.exists() and a.only:
            old = pd.read_csv(path)
            new = pd.concat([old[~old.model.isin(new.model)], new])
        new.to_csv(path, index=False)
        print(f"\nসারাংশ: {path}")


if __name__ == "__main__":
    main()
