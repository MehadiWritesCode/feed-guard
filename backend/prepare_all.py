#!/usr/bin/env python3
"""
FeedGuard - prepare_all.py
Sob dataset ek command-e clean kore data/clean/ e rakhe.

Chalate (backend/ folder theke, jekhane data/ ache):
    python prepare_all.py --data-dir data --out-dir data/clean
    python prepare_all.py --only fakenews_en,clickbait_bn      # shudhu kichu dataset

Output (prottek dataset er jonno):
    <name>_all.csv    sob row (content,label,split + extra column)
    <name>_train.csv  80%
    <name>_test.csv   20%   (train er sathe EXACT overlap 0)
    prepare_report.json   ki ki drop holo tar hishab

Label convention (binary dataset): 1 = fake / clickbait / hate / toxic, 0 = normal.
Emotion dataset: label = emotion name (string).

Ki ki kora hoy:
  * ZWNJ/ZWJ remove, HTML/URL remove, Bangla digit -> 0-9
  * shobder bhitor ’ ; junk join kora (জে’লা -> জেলা)  [space diye na]
  * "N hours ago" ar timestamp remove
  * mojibake / Bangla letter nai emon row drop
  * same text + different label (conflict) drop, duplicate drop, AGE split, tarpor split
  * English fake news: "(Reuters)", dateline, Getty/featured image shob source token remove
  * Clickbait BN: title er shesh er site name (- Techzoom.TV) remove, split domain dhore
"""
import argparse
import json
import os
import re
import sys
import unicodedata

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, train_test_split

SEED = 42
BN = r"\u0980-\u09FF"

_URL = re.compile(r"(?:https?://\S+|www\.\S+)")
_HTML = re.compile(r"<[^>]+>")
_PUNCT = re.compile(rf"[^\w\s{BN}]")
_SPACE = re.compile(r"\s+")
_REPEAT = re.compile(r"(.)\1{2,}")
_MOJIBAKE = re.compile(r"(?:Ã.|à¦|à§|â€|ï¿½)")
_BN_RE = re.compile(rf"[{BN}]")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# site filter ফাঁকি দিতে shobder bhitor ’ ; dhukiye dey (জে’লা, কাঁ;টা) -> join korte hobe
_INWORD_JUNK = re.compile(rf"(?<=[{BN}])[’'ʼ‘;`](?=[{BN}])")
_AGO = re.compile(r"\b\d+\s*(?:seconds?|minutes?|hours?|days?)\s+ago\b", re.I)
_MONTHS = "জানুয়ারি|ফেব্রুয়ারি|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর"
_DATE = re.compile(rf"\d{{1,2}}\s+(?:{_MONTHS}),?\s+\d{{4}}(?:\s+\d{{1,2}}:\d{{2}})?")
_SITE_SUFFIX = re.compile(r"\s*[-–—|]\s*[A-Za-z][A-Za-z0-9 .]{2,40}$")


def clean_text(text, lang):
    t = unicodedata.normalize("NFC", str(text))
    t = t.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "").replace("\ufffd", "")
    t = _HTML.sub(" ", t)
    t = _URL.sub(" ", t)
    t = t.translate(_BN_DIGITS)
    t = _INWORD_JUNK.sub("", t)      # PUNCT strip er AGE
    t = _AGO.sub(" ", t)
    t = _DATE.sub(" ", t)
    t = _PUNCT.sub(" ", t)
    t = _REPEAT.sub(r"\1\1", t)
    if lang == "en":
        t = t.lower()
    return _SPACE.sub(" ", t).strip()


# ---------------------------------------------------------------- pre-clean hooks
_EN_DATELINE = re.compile(r"^[^()\n]{0,80}\(\s*Reuters\s*\)\s*[-–—:]*\s*", re.I)
_EN_REUTERS = re.compile(r"\(\s*reuters\s*\)", re.I)
_EN_SOURCES = re.compile(
    r"\b(?:reuters|getty images?|21st century wire|breitbart|featured image|image via|photo by)\b", re.I)


def _has(series, pattern):
    """Python re diye check (pandas er regex engine Bangla \\u range bojhe na)."""
    return series.map(lambda t: bool(pattern.search(t)))


def strip_en_sources(s):
    """English fake news: source/dateline shortcut remove (Reuters etc.)."""
    def f(t):
        t = _EN_DATELINE.sub("", t)
        t = _EN_REUTERS.sub(" ", t)
        return _EN_SOURCES.sub(" ", t)
    return s.map(f)


def strip_site_suffix(s):
    """Bangla title er shesh er '- Techzoom.TV' type site name remove."""
    return s.map(lambda t: _SITE_SUFFIX.sub("", t) if _BN_RE.search(t) else t)


def host_of(url):
    m = re.match(r"https?://([^/]+)", str(url))
    return re.sub(r"^www\.", "", m.group(1).lower()) if m else "unknown"


# ---------------------------------------------------------------- common pipeline
def finalize(name, df, lang, out_dir, *, pre=None, min_words=2, key_len=None,
             group_col=None, extras=(), need_bn=False, notes=None, conflict="drop"):
    st = dict(notes or {})
    df = df.copy()
    df["raw"] = df["raw"].fillna("").astype(str)
    st["raw_rows"] = int(len(df))

    def drop(mask_keep, key):
        nonlocal df
        n = len(df)
        df = df[mask_keep(df)]
        st[key] = int(n - len(df))

    drop(lambda d: d["label"].notna(), "drop_null_label")
    drop(lambda d: ~_has(d["raw"], _MOJIBAKE), "drop_mojibake")
    if need_bn:
        drop(lambda d: _has(d["raw"], _BN_RE), "drop_no_bangla_letter")

    if pre:
        df["raw"] = pre(df["raw"])
    df["content"] = df["raw"].map(lambda t: clean_text(t, lang))
    drop(lambda d: d["content"].str.split().str.len().fillna(0) >= min_words, "drop_too_short")

    df["_key"] = df["content"].str[:key_len] if key_len else df["content"]
    nun = df.groupby("_key")["label"].nunique()
    conflict_keys = nun[nun > 1].index
    st["label_conflict_groups"] = int(len(conflict_keys))
    if conflict == "max":      # binary only: kono ekbar 1 (fake/toxic) hole 1 dhoro
        df["label"] = df.groupby("_key")["label"].transform("max")
        st["conflict_policy"] = "max (kono ekbar positive hole positive)"
    else:
        drop(lambda d: ~d["_key"].isin(conflict_keys), "drop_label_conflict")
        st["conflict_policy"] = "drop"
    n = len(df)
    df = df.drop_duplicates("_key").reset_index(drop=True)
    st["drop_duplicates"] = int(n - len(df))

    y = df["label"]
    if group_col:
        g = df[group_col].fillna("unknown")
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        tr, te = next(sgkf.split(df, y, g))
    else:
        tr, te = train_test_split(np.arange(len(df)), test_size=0.2, random_state=SEED, stratify=y)
    df["split"] = "train"
    df.loc[te, "split"] = "test"

    leak = len(set(df.loc[df.split == "train", "_key"]) & set(df.loc[df.split == "test", "_key"]))
    st["final_rows"] = int(len(df))
    st["train_rows"] = int((df.split == "train").sum())
    st["test_rows"] = int((df.split == "test").sum())
    st["train_test_exact_leak"] = int(leak)
    st["label_balance"] = {str(k): round(float(v), 3) for k, v in y.value_counts(normalize=True).items()}
    if group_col:
        gtr = set(df.loc[df.split == "train", group_col])
        gte = set(df.loc[df.split == "test", group_col])
        st["train_test_group_overlap"] = int(len(gtr & gte))

    cols = ["content", "label", "split"] + [c for c in extras if c in df.columns]
    if group_col and group_col not in cols:
        cols.append(group_col)
    os.makedirs(out_dir, exist_ok=True)
    df[cols].to_csv(f"{out_dir}/{name}_all.csv", index=False)
    df.loc[df.split == "train", cols].to_csv(f"{out_dir}/{name}_train.csv", index=False)
    df.loc[df.split == "test", cols].to_csv(f"{out_dir}/{name}_test.csv", index=False)
    return st


# ---------------------------------------------------------------- dataset loaders
def ds_fakenews_bn(d, out, a):
    parts = [pd.read_csv(f"{d}/bangla/{s}_cleaned.csv") for s in ("train", "val", "test")]
    df = pd.concat(parts, ignore_index=True)
    fake = {int(x) for x in a.fake_labels_bn.split(",")}
    df = df.dropna(subset=["Label"])
    df["orig_label"] = df["Label"].astype(int)
    out_df = pd.DataFrame({
        "raw": df["Headline"].fillna("").astype(str) + " " + df["Content"].fillna("").astype(str),
        "label": df["orig_label"].isin(fake).astype(int),
        "orig_label": df["orig_label"],
    })
    return finalize("fakenews_bn", out_df, "bn", out, key_len=300, need_bn=True, min_words=5,
                    extras=("orig_label",), conflict=a.bn_fake_conflict,
                    notes={"fake_labels_used": sorted(fake)})


def ds_fakenews_en(d, out, a):
    df = pd.read_csv(f"{d}/english/WELFake_Dataset.csv")
    n0 = len(df)
    df = df.dropna(subset=["title", "text"], how="all")
    lab = df["label"].astype(int)
    if not a.welfake_1_is_fake:           # default: 1 = fake (data theke verify kora)
        lab = 1 - lab
    out_df = pd.DataFrame({
        "raw": df["title"].fillna("").astype(str) + " " + df["text"].fillna("").astype(str),
        "label": lab,
    })
    return finalize("fakenews_en", out_df, "en", out, pre=strip_en_sources, key_len=300, min_words=10,
                    notes={"drop_all_null": int(n0 - len(df)),
                           "label_meaning": "1=fake (WELFake data te label 1 = fake, doc er ulta)"})


def ds_clickbait_bn(d, out, a):
    df = pd.concat([pd.read_csv(f"{d}/bangla_clickbait/{s}.csv") for s in ("train", "dev", "test")],
                   ignore_index=True)
    out_df = pd.DataFrame({
        "raw": df["title"].fillna("").astype(str),
        "label": df["label"],
        "domain": df["domain"].map(host_of),
    })
    return finalize("clickbait_bn", out_df, "bn", out, pre=strip_site_suffix, need_bn=True,
                    group_col="domain", min_words=2)


def ds_clickbait_en(d, out, a):
    df = pd.read_csv(f"{d}/clickbait_data.csv")
    out_df = pd.DataFrame({"raw": df["headline"], "label": df["clickbait"]})
    return finalize("clickbait_en", out_df, "en", out, min_words=2)


EMO6 = ["Love", "Joy", "Surprise", "Anger", "Sadness", "Fear"]


def ds_emotion_bn(d, out, a):
    df = pd.concat([pd.read_csv(f"{d}/bangla_emotion/{s}.csv") for s in ("Train", "Val", "Test")],
                   ignore_index=True)
    n_multi = int((df[EMO6].sum(axis=1) != 1).sum())
    df = df[df[EMO6].sum(axis=1) == 1]                       # single-label only
    out_df = pd.DataFrame({"raw": df["Data"], "label": df[EMO6].idxmax(axis=1).str.lower()})
    return finalize("emotion_bn", out_df, "bn", out, need_bn=True, min_words=2,
                    notes={"drop_multi_or_no_label": n_multi})


def ds_hate_bn(d, out, a):
    df = pd.read_csv(f"{d}/bangla_hate/bengali_hate_speech.csv")
    out_df = pd.DataFrame({"raw": df["sentence"], "label": df["hate"], "category": df["category"]})
    return finalize("hate_bn", out_df, "bn", out, need_bn=True, min_words=1, extras=("category",))


TOX9 = ["Vulgar-based", "Religious-Hostility", "Troll-based", "Insult-based", "Loathe-based",
        "Threat-based", "Race-based", "Sexual-based", "Political-Chaos"]


def ds_toxicity_banglish(d, out, a):
    df = pd.read_excel(f"{d}/banglish_toxicity/Banglish.xlsx")
    tox_sum = df[TOX9].sum(axis=1)
    bad = ((df["Non-Toxic"] == 1) & (tox_sum > 0)) | ((df["Non-Toxic"] == 0) & (tox_sum == 0))
    n_bad = int(bad.sum())
    df = df[~bad]
    out_df = pd.DataFrame({"raw": df["Text"], "label": 1 - df["Non-Toxic"]})
    for c in TOX9:
        out_df[c] = df[c].values
    return finalize("toxicity_banglish", out_df, "en", out, min_words=1, extras=tuple(TOX9),
                    notes={"drop_inconsistent_toxic_flags": n_bad})


def ds_emotion_80k(d, out, a):
    df = pd.read_excel(f"{d}/bangla_banglish_emotion/Bengali_Banglish_80K_Dataset.xlsx")
    out_df = pd.DataFrame({
        "raw": df["Bengali"],
        "label": df["Label"].astype(str).str.lower().str.strip(),
        "banglish": df["Banglish"].fillna("").astype(str).map(lambda t: clean_text(t, "en")),
        "english": df["English"].fillna("").astype(str).map(lambda t: clean_text(t, "en")),
    })
    return finalize("emotion_80k", out_df, "bn", out, need_bn=True, min_words=2,
                    extras=("banglish", "english"),
                    notes={"note": "ek row = ek bakko, 3 bhasha; split row dhore tai leak nai. "
                                   "label schema: disgust ache, love nai (bangla_emotion er ulta)"})


DATASETS = {
    "fakenews_bn": ds_fakenews_bn,
    "fakenews_en": ds_fakenews_en,
    "clickbait_bn": ds_clickbait_bn,
    "clickbait_en": ds_clickbait_en,
    "emotion_bn": ds_emotion_bn,
    "hate_bn": ds_hate_bn,
    "toxicity_banglish": ds_toxicity_banglish,
    "emotion_80k": ds_emotion_80k,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default=None, help="default: <data-dir>/clean")
    ap.add_argument("--only", default="", help="comma separated: " + ",".join(DATASETS))
    ap.add_argument("--fake-labels-bn", default="0,1,2",
                    help="BanFakeNews e kon label gulo 'fake' (default 0,1,2; 3 = authentic). "
                         "Label gulo nije pore verify kore thik koro.")
    ap.add_argument("--bn-fake-conflict", choices=["drop", "max"], default="drop",
                    help="BanFakeNews e ekoi lekha 3 (authentic) + 0/1/2 (fake) duto label e ache. "
                         "drop = oigulo bad (default, safe); max = kono ekbar fake hole fake.")
    ap.add_argument("--welfake-1-is-fake", type=int, default=1,
                    help="WELFake e label 1 = fake (default 1). Ulta hole 0 dao.")
    a = ap.parse_args()
    out = a.out_dir or os.path.join(a.data_dir, "clean")
    todo = [x.strip() for x in a.only.split(",") if x.strip()] or list(DATASETS)
    unknown = [x for x in todo if x not in DATASETS]
    if unknown:
        sys.exit(f"Unknown dataset: {unknown}. Valid: {list(DATASETS)}")

    report = {}
    for name in todo:
        print(f"\n=== {name} ...", flush=True)
        try:
            report[name] = DATASETS[name](a.data_dir, out, a)
            r = report[name]
            print(f"    raw={r['raw_rows']} -> final={r['final_rows']} "
                  f"(train {r['train_rows']} / test {r['test_rows']}) leak={r['train_test_exact_leak']}")
            drops = {k: v for k, v in r.items() if k.startswith("drop_") and v}
            print(f"    dropped: {drops}")
            print(f"    label balance: {r['label_balance']}")
        except FileNotFoundError as e:
            report[name] = {"error": f"file nai: {e.filename}"}
            print(f"    SKIP - file nai: {e.filename}")
        except Exception as e:      # ekta fail korle baki cholbe
            report[name] = {"error": repr(e)}
            print(f"    ERROR: {e!r}")

    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "prepare_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\nDone. Output: {out}/  (report: prepare_report.json)")


if __name__ == "__main__":
    main()
