# Data Pipeline (from raw datasets to training files)

Public datasets are messy: duplicates, label mistakes, broken characters, and hidden
shortcuts that make a model look better than it is. `backend/prepare_all.py` cleans all
of them in one command and writes training-ready files to `backend/data/clean/`.

```
data/<raw datasets>  →  prepare_all.py  →  data/clean/*_train.csv, *_test.csv
                                                   │
                       train_*.py  ◀───────────────┘            (6 models)
                           │
                    models/*.pkl  →  generate_reports.py  →  Z_DOCS/figures/
```

The two **Banglish** models (`train_toxicity_banglish.py`, `train_emotion_banglish.py`)
are the exception: they read their `.xlsx` files directly and split them themselves
(85/15, `random_state=42`, de-duplicated first).

---

## Raw data layout (`backend/data/`, gitignored)

```
data/
├── bangla/                    train_cleaned.csv, val_cleaned.csv, test_cleaned.csv   (fake news BN)
├── bangla_clickbait/          train.csv, dev.csv, test.csv
├── bangla_emotion/            Train.csv, Val.csv, Test.csv
├── bangla_hate/               bengali_hate_speech.csv
├── bangla_banglish_emotion/   Bengali_Banglish_80K_Dataset.xlsx
├── banglish_toxicity/         Banglish.xlsx
├── english/                   WELFake_Dataset.csv
├── clickbait_data.csv         (English clickbait)
└── clean/                     ← created by prepare_all.py
```

## Running it

From `backend/`:

```bash
python prepare_all.py --data-dir data --out-dir data/clean
python prepare_all.py --only fakenews_en,clickbait_bn          # a subset
```

| Option                  | Meaning                                                                          |
| ----------------------- | -------------------------------------------------------------------------------- |
| `--fake-labels-bn 0,1,2`| which BanFakeNews labels count as "fake" (3 = authentic)                         |
| `--bn-fake-conflict`    | `drop` (default): drop articles that carry both authentic and fake labels; `max`: treat them as fake |
| `--welfake-1-is-fake 1` | WELFake: label 1 = fake (verified from the data); pass `0` if your copy differs  |
| `--no-emotion-swap`     | turn **off** the Anger↔Sadness fix (see below)                                   |

Each dataset prints what it removed and a leak check. A full report is saved in
`data/clean/prepare_report.json`.

## What every dataset goes through

1. **Merge** the original train/dev/val/test files (their own splits overlap).
2. **Remove broken rows:** mojibake, rows with no Bangla letters (Bangla sets), empty or
   too-short text.
3. **Clean the text:** NFC normalize; remove HTML and URLs; Bangla digits → 0-9; delete
   zero-width joiner/non-joiner; join in-word junk characters; remove "N hours ago" and
   timestamps; strip punctuation; collapse 3+ repeated letters.
4. **Drop label conflicts:** identical text with different labels is noise.
5. **Drop duplicates** (long articles are compared on their first 300 characters).
6. **Then split** 80/20, stratified, seed 42. Splitting _after_ de-duplicating is what
   guarantees `train ∩ test = 0` (printed as `leak=0`).

Output columns: `content`, `label`, `split`, plus dataset-specific extras (`orig_label`,
`domain`, `category`, ...).

## Label conventions

| Dataset            | `label` in `data/clean`                          |
| ------------------ | ------------------------------------------------ |
| fake news (EN, BN) | **1 = fake**, 0 = real                           |
| clickbait (EN, BN) | 1 = clickbait                                    |
| hate (BN)          | 1 = hate                                         |
| toxicity Banglish  | 1 = toxic                                        |
| emotion            | emotion name (`joy`, `anger`, ...)               |

> **Careful:** the saved _fake-news models_ use the opposite convention, `0 = fake, 1 =
> real`, because `models/fake_news.py` reads `P(class 0)` as the fake score. The two
> `train_fake_news_*.py` scripts flip the label (`1 - label`) when loading, so you do not
> need to do anything, but do not "fix" it in only one place.

## What each dataset lost (run of 2026-11-30)

| Dataset (`--only` name) | Raw rows | Final | Removed (why)                                                                 | Train / Test | Balance |
| ----------------------- | -------: | ----: | ----------------------------------------------------------------------------- | ------------ | ------- |
| `fakenews_bn`           | 60,544 | 53,146 | 5,240 label conflicts · 2,151 duplicates · 6 no Bangla · 1 short             | 42,516 / 10,630 | 85% real / 15% fake |
| `fakenews_en`           | 72,134 | 63,127 | 8,763 duplicates · 208 too short · 36 mojibake                               | 50,501 / 12,626 | 55% real / 45% fake |
| `clickbait_bn`          | 15,056 | 14,114 | 917 duplicates · 25 label conflicts                                          | 11,237 / 2,877 | 66% / 34% clickbait |
| `clickbait_en`          | 32,000 | 31,997 | 2 duplicates · 1 short                                                       | 25,597 / 6,400 | 50 / 50 |
| `emotion_bn`            | 19,214¹ | 18,936 | 202 duplicates · 76 label conflicts (+3,525 multi-label rows dropped first¹) | 15,148 / 3,788 | joy 40% … fear 1% |
| `hate_bn`               | 30,000 | 29,644 | 227 duplicates · 71 no Bangla · 58 label conflicts                           | 23,715 / 5,929 | 67% / 33% hate |
| `toxicity_banglish`     | 10,231 | 10,109 | 122 duplicates · 3 inconsistent toxic flags                                  | 8,087 / 2,022 | 50 / 50 |
| `emotion_80k`           | 80,098 | 76,733 | 2,606 duplicates · 306 no Bangla · 291 short · 162 label conflicts           | 61,386 / 15,347 | 6 classes |

¹ `emotion_bn` is counted after the multi-label rows were removed (the original files hold
22,739 rows). `toxicity_banglish` and `emotion_80k` are cleaned by `prepare_all.py` for
reference, but their models are trained from the `.xlsx` files by their own scripts.

---

## Problems found in the raw data (and what was done)

These were found by inspecting the datasets and the trained models' behaviour. Each one
silently hurt accuracy or inflated the reported score.

| # | Problem | Evidence | Fix |
| - | ------- | -------- | --- |
| 1 | **Bangla words were shredded by the default tokenizer.** scikit-learn's `\w\w+` pattern splits at Bangla vowel signs: `কলকাতায় বোমা বিস্ফোরণে নিহত` became `['কলক','রণ','হত']`. | direct test | Bangla word vectorizers use `token_pattern=r"\S+"` (text is already space-separated). |
| 2 | **Train/test leakage.** Same texts in several files and in both splits. | e.g. 553 identical articles train∩test (fake news BN), 192 identical titles (clickbait BN), 3,013 of 11,615 test rows already in train (Banglish emotion, after a normalizer change) | merge → de-duplicate → split once. |
| 3 | **English fake-news labels reversed.** WELFake label 1 is _fake_ although its documentation says real. | label-1 titles are "UNBELIEVABLE! … [VIDEO]"; label-0 are wire-service reports | label meaning fixed in `prepare_all.py`; training scripts flip to the model convention. |
| 4 | **"Reuters" shortcut.** `(Reuters)` in 21,282 articles, ≈100% real. | label mean 0.001 | source tags, datelines and a few source names stripped. |
| 5 | **Same article, opposite labels** (BanFakeNews). | 2,601 article groups hold both label 3 and labels 0/1/2 | dropped (or `--bn-fake-conflict max`). |
| 6 | **Clickbait label depends on the website** (7% … 66% by site) and site names trail the titles. | per-domain label means | suffix stripped; split grouped by website. |
| 7 | **Obfuscated words:** sites insert `’` or `;` inside words (`জে’লা`, `কাঁ;টা`). The old cleaner turned them into spaces, splitting each word. ~13% of fake-news rows and 15% of clickbait titles. | regex count | characters between two Bangla letters are removed (words are joined). |
| 8 | **Zero-width characters** (ZWNJ/ZWJ) were replaced by spaces, splitting words (`আমি‌কে` → `আমি কে`). | direct test | removed. |
| 9 | **Timestamps and "2 hours ago"** inside headlines/content: free shortcuts about the source. | samples | stripped. |
| 10 | **Broken characters** (`�`, mojibake) even in the "cleaned" files. | samples | `�` deleted; mojibake rows dropped. |
| 11 | **EmoNoBa: `Anger` and `Sadness` are swapped.** | top words per column | swapped back (see below). |
| 12 | **Emotion label order mismatch** (a bug in saving, not in the data): `emotion_labels_bn.pkl` listed names in a different order than the model's output columns, so the app showed the wrong emotion names. | `joy` support was 46 in the report | the script now saves `model.classes_`. |
| 13 | **Hate data: `বাচ্চা` ≈ hate** (83% hate rows) and some clear insults labelled "not hate". | word statistics | not fixed yet; listed in _Limitations_. |
| 14 | **Model picked by accuracy** on imbalanced data (Naive Bayes won emotion while never predicting `fear`). | per-class report | selection by macro-F1 / fake-class F1. |

### Anger / Sadness swap (important for anyone re-training)

`prepare_all.py` now swaps the two names by default. The model that is deployed today was
trained **before** that option existed, on data/clean files where the names were still
swapped. To keep the app correct without retraining, `models/emotion_labels_bn.pkl` was
rewritten as:

```
model.classes_        = ['anger', 'fear', 'joy', 'love', 'sadness', 'surprise']   (names as in the dataset)
emotion_labels_bn.pkl = ['sadness', 'fear', 'joy', 'love', 'anger', 'surprise']   (what the app shows)
```

- If you **re-run `prepare_all.py` (swap ON) and retrain** `train_emotion_bn.py`, the new
  model already has correct names and the script saves `classes_` itself. **Do not repeat
  the manual relabel.**
- If you only **restore an old `.pkl`**, restore its matching `emotion_labels_bn.pkl` too.

## Train / serve parity (why `bn_text_utils.py` matters)

Training cleans text with `clean_text()` in `prepare_all.py`; the live backend cleans with
`normalize_bn_text()` in `models/bn_text_utils.py`. **The two must stay identical for
Bangla.** If they drift, a model sees words at prediction time that it never saw in
training. Changing one means retraining all four Bangla models together (fake news,
clickbait, emotion, hate). `models/fake_news.py` now also cleans Bangla text before
scoring, because its vectorizer splits on whitespace.

## Checking a single dataset

```bash
python data_audit.py --path data/bangla_hate/bengali_hate_speech.csv --text sentence --label hate --lang bn
```

`data_audit.py` only reports (nulls, mojibake, duplicates, label conflicts, balance, leak)
and writes a cleaned copy; `prepare_all.py` is the one used for real training.

## Credits

Banglish emotion: Faisal et al., 2024, _Bengali & Banglish: A Monolingual Dataset for
Emotion Detection in Linguistically Diverse Contexts_, Mendeley Data V2,
DOI 10.17632/4dnrwbxt8n.2 (CC BY 4.0). Banglish toxicity: Nuha, Anjum & Ullah, 2025,
_Code-mixed Chaos: Multi-labeled Banglish & Bangla Corpus for Toxicity analysis_, Mendeley
Data V1, DOI 10.17632/23dp3t88vk.1 (CC BY 4.0). Check the licence of every other dataset
before publishing the project.
