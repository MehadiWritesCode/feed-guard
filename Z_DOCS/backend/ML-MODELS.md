# About the AI Models

FeedGuard uses **5 signals** to decide if a Facebook post or comment is harmful. Four
come from trained models, one (Sentiment) is calculated from another model's output.

The backend routes every text to one of **three language paths**, chosen automatically
by `detect_lang()` in `models/bn_text_utils.py`:

| Path       | Detected when                                             | Example                  |
| ---------- | --------------------------------------------------------- | ------------------------ |
| `bn`       | the text contains Bangla script (U+0980–U+09FF)           | `আমি তোমাকে ভালোবাসি`    |
| `banglish` | Latin letters, but enough romanized-Bangla marker words   | `tumi onek valo manush`  |
| `en`       | everything else                                           | `This is a great video`  |

> **Last full retrain:** 2026-11-30 (data cleaning + retraining of the Bangla models, the
> English fake-news and the English clickbait model). Read `DATA-PIPELINE.md` for what
> was fixed in the data, `TRAINING-GUIDE.md` for how to repeat it, and
> `EVALUATION-REPORTS.md` for the graphs (confusion matrices, ROC, PR, ...).

---

## Quick Summary

| Signal    | English                                  | Bangla (script)                          | Banglish (romanized)                              |
| --------- | ---------------------------------------- | ---------------------------------------- | ------------------------------------------------- |
| Toxicity  | Pretrained `unitary/toxic-bert`          | Self-trained, Logistic Regression        | Self-trained: toxic/not + 9 toxic _types_         |
| Clickbait | Self-trained, Logistic Regression        | Self-trained, Random Forest              | — (not supported, see "limited" below)            |
| Emotion   | Self-trained, Logistic Regression        | Self-trained, Logistic Regression        | Self-trained, Logistic Regression (6 classes)     |
| Fake News | Self-trained, ANN (MLP)                  | Self-trained, ANN (MLP)                  | — (not supported)                                 |
| Sentiment | Derived from Emotion (no model)         | Derived from Emotion (no model)          | Derived from Emotion (no model)                   |

Bangla/Banglish models use **word + character TF-IDF** features combined; English
models use word TF-IDF. All run on a normal CPU.

---

## How to read the numbers in this document

- Every number comes from a **held-out test set** that was **de-duplicated before
  splitting**, so the same text never sits in both train and test.
- On imbalanced tasks (fake news 15% fake, emotion with a 1% class) **accuracy alone is
  misleading**. The Bangla fake-news, clickbait and emotion scripts therefore pick the
  winning algorithm by **F1** (fake-class F1 for fake news, macro-F1 for clickbait and
  emotion), not by accuracy.
- All datasets are **public datasets, not real Facebook feeds**. Real posts are longer,
  mixed-language and full of memes, so expect lower accuracy there. See _Limitations_.
- The deployed flag thresholds (see _How signals combine_) are higher than the 0.50
  used in the tables below, so in the app fewer items are flagged but with higher
  precision. `threshold_analysis.png` in each model's figure folder shows the exact
  trade-off.

### Results at a glance (test sets, threshold 0.50)

| Model (file prefix)       | Winner (algorithm)  | Test rows | Accuracy | F1 (selection metric)            |
| ------------------------- | ------------------- | --------: | -------: | -------------------------------- |
| English fake news         | ANN (MLP)           |    12,626 |    0.933 | macro-F1 0.93                    |
| Bangla fake news          | ANN (MLP)           |    10,630 |    0.960 | **fake-class F1 0.861**          |
| English clickbait         | Logistic Regression |     6,400 |    0.95  | macro-F1 0.95                    |
| Bangla clickbait          | Random Forest       |     2,877 |    0.828 | **macro-F1 0.788**               |
| Bangla emotion (6 class)  | Logistic Regression |     3,788 |    0.629 | **macro-F1 0.516**               |
| Bangla hate speech        | Logistic Regression |     5,929 |    0.904 | macro-F1 0.89 (hate-class F1 0.86) |
| English emotion (6 class) | Logistic Regression |     (HF test split) | 0.89 | unchanged since the first release |
| Banglish toxicity         | Logistic Regression |     1,517 |    0.935 | macro-F1 0.935 (test set is 50% toxic, so real precision will be lower) |
| Banglish emotion (6 class) | Logistic Regression |    11,616 |    0.593 | macro-F1 0.590 |

Graphs for each row: `Z_DOCS/figures/02_models/<model>/` (see `EVALUATION-REPORTS.md`).
Every number is also in each folder's `metrics.json`. A fuller, honest reading of these
numbers (including the thresholds the app really uses) is in `analysis/output.md`; what the
models cannot do is in `analysis/limitation.md`.

---

## 1. Toxicity Detection

**What it does:** Checks how toxic, insulting, obscene or threatening a text sounds.

**English:** `unitary/toxic-bert`, a ready-made HuggingFace model trained on the Jigsaw
Toxic Comments data. No training and no `.pkl`; it downloads itself the first time the
backend starts (needs internet once).

**Bangla (script):** self-trained binary model (hate / not hate).

- Data: a Bangla hate-speech comment dataset (30,000 rows → **29,644** after cleaning,
  33% hate). Cleaning removed 227 duplicates, 71 rows without Bangla letters and 58 rows
  whose identical text had conflicting labels.
- Features: word TF-IDF (`token_pattern=\S+`) + character TF-IDF, from text cleaned by
  `normalize_bn_text()`.
- Result: **Logistic Regression won, accuracy 0.904**; hate class precision 0.85,
  recall 0.86, F1 0.86.

<details><summary>All algorithms compared (accuracy)</summary>

| Algorithm | Accuracy |
| --------- | -------: |
| Logistic Regression | 0.9044 |
| Random Forest | 0.9012 |
| Gradient Boosting | 0.8954 |
| SVM (LinearSVC) | 0.8900 |
| ANN (MLP) | 0.8836 |
| AdaBoost | 0.8657 |
| Naive Bayes | 0.8642 |
| Decision Tree | 0.8575 |
| KNN | 0.8182 |

</details>

**Known weakness:** the word `বাচ্চা` appears in 1,479 training rows and **83% of them
are hate** (the overall rate is 34%), because the dataset is full of "…র বাচ্চা" insults.
The model therefore over-scores harmless sentences containing it. The dataset also has
some obvious insults labelled "not hate". Fixing the labels and adding harmless
examples is the most useful next improvement for this model.

**Banglish (romanized):** `train_toxicity_banglish.py` trains two models on the
_Code-mixed Chaos_ corpus (Nuha, Anjum & Ullah, 2025, Mendeley Data, CC BY 4.0):

1. a binary toxic / non-toxic Logistic Regression (`toxicity_model_banglish.pkl`),
   whose score is used for flagging (deployed threshold **0.80**);
2. a one-vs-rest multi-label model for the 9 toxic _types_ (Vulgar, Religious-Hostility,
   Troll, Insult, Loathe, Threat, Race, Sexual, Political-Chaos), used to explain _why_
   something was flagged. "Soft" types only (trolling / political chaos) are not flagged
   by default.

The Banglish dataset is about half toxic by construction, so precision on a real feed
will be lower than on its test set; the training script prints an estimate for an assumed
5% toxic share.

**Output example:**

```json
{ "toxic": 0.82, "severe_toxic": 0.4, "obscene": 0.61, "threat": 0.05,
  "insult": 0.55, "identity_hate": 0.1, "toxicity_score": 0.82 }
```

The Bangla model is binary, so only `toxic` and `toxicity_score` are filled in; the
English-only sub-categories stay `0`.

---

## 2. Clickbait Detection

**What it does:** Estimates how much a headline/post looks like clickbait.

**English:** the Kaggle _Clickbait Dataset_ (32,000 headlines, 50/50). TF-IDF → Logistic
Regression. After cleaning: 31,997 rows, test accuracy **0.95** (precision and recall
0.94–0.96 for both classes).

**Bangla:** a Bangla clickbait news dataset (BanglaBait-style, 15,056 rows → **14,114**
after cleaning, 33.6% clickbait).

- Two fixes matter here: the site name was stuck to the end of many titles
  (`… - Techzoom.TV`), and the **label depends heavily on the website** (clickbait rate
  from 7% on one news site to 66% on another). So the site name is stripped and the
  train/test split is **grouped by website**: the test set contains only sites the model
  never saw. This makes the score lower but honest.
- Result: **Random Forest won**, accuracy 0.828, macro-F1 0.788; clickbait class
  precision 0.69, recall 0.70.

<details><summary>All algorithms compared (macro-F1 / accuracy)</summary>

| Algorithm | macro-F1 | Accuracy |
| --------- | -------: | -------: |
| Random Forest | 0.7876 | 0.8283 |
| Gradient Boosting | 0.7731 | 0.8345 |
| Naive Bayes | 0.7670 | 0.8120 |
| Logistic Regression | 0.7669 | 0.8026 |
| ANN (MLP) | 0.7374 | 0.7807 |
| SVM (LinearSVC) | 0.7321 | 0.7689 |
| AdaBoost | 0.7282 | 0.8071 |
| KNN | 0.7102 | 0.7908 |
| Decision Tree | 0.6661 | 0.7157 |

</details>

**What "clickbait" means here:** the Bangla labels are closer to "tabloid-style,
sensational headline" than to the strict definition (a headline that _withholds_ the key
fact to force a click). A plain news headline with dramatic details can therefore score
high. Labelling a few hundred headlines with the strict definition would be the best
improvement.

**English caveat:** trained on headline-style text, it tends to over-score short casual
posts ("He is awesome. You should see him." scored 80% in a live test).

**Banglish:** not supported. The model does not understand romanized Bangla, so a low
score would mean "don't understand", not "safe"; the scoring code drops this signal for
Banglish.

---

## 3. Emotion Detection

**What it does:** Predicts the dominant emotion: sadness, joy, love, anger, fear,
surprise (Banglish also has _disgust_).

**English:** `dair-ai/emotion` (~20,000 tweets). TF-IDF → Logistic Regression.
Overall accuracy **0.89** (sadness F1 0.93, joy 0.91, anger 0.87, fear 0.88, love 0.73,
surprise 0.67). Not retrained in the last round.

**Bangla:** the EmoNoBa-style Bangla emotion dataset (22,739 rows). Only rows with
**exactly one** emotion are used (3,525 multi-label rows are dropped) → 18,936 rows.

> ⚠️ **The dataset's `Anger` and `Sadness` column names are swapped.** The `Sadness`
> column holds swear words and "hang them" demands, the `Anger` column holds crying and
> pain (`কান্না`, `কষ্ট`, `চোখের জল`). `prepare_all.py` swaps them back by default. The
> currently deployed model was trained _before_ that fix and is corrected by its label
> file, see `DATA-PIPELINE.md` → "Anger / Sadness swap". The `emotion_labels_bn.pkl`
> file must always list names in the **same order as the model's `classes_`**.

- Result: **Logistic Regression won, macro-F1 0.516**, accuracy 0.629. Per-class F1:

| Emotion  | F1   | Test rows |
| -------- | ---: | --------: |
| anger    | 0.75 | 968 |
| joy      | 0.69 | 1,502 |
| sadness  | 0.57 | 679 |
| love     | 0.50 | 446 |
| surprise | 0.31 | 147 |
| fear     | 0.28 | 46 |

`fear` (only ~230 examples in total) and `surprise` are weak. Treat them as hints.

- The earlier script picked Naive Bayes by accuracy (0.64), but that model **never
  predicted `fear`** and almost never `surprise`. Selecting by macro-F1 fixed this.
- Accuracy does **not** drop for short texts (1–3 words: 0.70, 6–10 words: 0.63), so the
  short length of comments is not the bottleneck; label noise and few examples are.

<details><summary>All algorithms compared (macro-F1 / accuracy)</summary>

| Algorithm | macro-F1 | Accuracy |
| --------- | -------: | -------: |
| Logistic Regression | 0.5155 | 0.6286 |
| SVM (LinearSVC) | 0.4998 | 0.6415 |
| Random Forest | 0.4868 | 0.6201 |
| ANN (MLP) | 0.4636 | 0.6138 |
| Gradient Boosting | 0.4338 | 0.6317 |
| Naive Bayes | 0.4126 | 0.6415 |
| KNN | 0.3675 | 0.5705 |
| Decision Tree | 0.3419 | 0.4784 |
| AdaBoost | 0.2666 | 0.4958 |

</details>

**Banglish:** trained on the parallel _Bengali & Banglish_ emotion dataset (Faisal et
al., 2024, Mendeley Data, CC BY 4.0), Banglish column, ~77,000 unique comments, six
classes including `disgust`. Word + char TF-IDF, Logistic Regression.

**Reliability gate:** `emotion.py` only reports an emotion when the top probability is at
least 0.35 (0.40 for Banglish) **and** leads the runner-up by at least 0.10. Otherwise the
result is `neutral` and `emotion_reliable` is `false`, and the negative-emotion score is
`0`. The response also carries `emotion_confidence` and `emotion_margin`.

`negative_emotion_score` = anger + fear + sadness (+ disgust for Banglish), only when the
emotion is reliable.

---

## 4. Fake News Detection (writing-style estimate, not a fact-check)

**What it does:** estimates how much a text _reads like_ the fake/misleading articles the
model was trained on. It **cannot check whether a claim is true**. The UI says so:
"Writing style resembles misleading news (model estimate, not a fact-check)".

**English:** WELFake (72,134 articles → **63,127** after cleaning). Facts that shaped the
cleaning:

- **In this data, label 1 = fake** (the dataset documentation says the opposite). The
  training script flips it so the saved model keeps FeedGuard's convention
  `0 = fake, 1 = real`.
- `(Reuters)` appeared in 21,282 articles and was ~100% "real", so the model could score
  97% by spotting "Reuters". The source tag, datelines and a few other source names are
  stripped. Accuracy fell from ~0.96 to **0.933**, the honest number.
- Even after that, style cues remain (weekday names and "said" lean real; "video",
  "breaking", "2016" lean fake). The dataset is 2016-era US politics, so expect weak
  transfer to Bangladeshi Facebook.

**Bangla:** a BanFakeNews-style dataset (headline + content, labels 0–3; label 3 =
authentic, 80% of the data). 60,544 rows → **53,146**; **15% fake**.

- The same article appeared with both an authentic and a non-authentic label in 2,601
  groups; those are dropped by default (`prepare_all.py --bn-fake-conflict max` keeps
  them as fake instead). Which of labels 0/1/2 count as fake is set by `--fake-labels-bn`
  (default `0,1,2`): check a few headlines of each label yourself.
- Because the data is imbalanced, the winner is chosen by **fake-class F1**:
  **ANN (MLP): fake-F1 0.861** (precision 0.88, recall 0.84), accuracy 0.960.
- `train_fake_news_bn.py` also saves a tuned threshold (`fake_news_threshold_bn.pkl`,
  0.787). It was tuned on the test set (slightly optimistic) and `fake_news.py` does
  **not** use it; deployed flagging uses 0.80.

<details><summary>All algorithms compared</summary>

English (accuracy): ANN (MLP) 0.9330 · SVM 0.9328 · Logistic Regression 0.9294 ·
Random Forest 0.9280 · Decision Tree 0.8667 · Naive Bayes 0.8433 · KNN 0.8193.

Bangla (fake-class F1 / accuracy): ANN (MLP) 0.8612 / 0.9597 · Random Forest 0.8514 /
0.9591 · Logistic Regression 0.8215 / 0.9446 · SVM 0.8106 / 0.9402 · KNN 0.8013 /
0.9473 · Naive Bayes 0.7557 / 0.9294 · Decision Tree 0.7187 / 0.9142.

</details>

**Gates (when the score is skipped):**

1. fewer than **15 words** → `fake_news_score: 0.0`, note `too_short_for_analysis`;
2. fewer than **2 news-reporting cues** (words like `পুলিশ`, `জানিয়েছেন`, `অভিযোগ`,
   `said`, `police`) → `0.0`, note `not_news_like`. Set `FAKE_NEWS_MIN_CUES=0` to disable.

So ordinary status updates, memes and analysis essays are not scored. The score is not
saved in `analyzed_posts`; it is recomputed on each request.

---

## 5. Sentiment (derived, not a separate model)

```
positive = joy + love
negative = sadness + anger + fear (+ disgust)
neutral  = surprise
→ the biggest group decides the label
```

Because Emotion works for all three language paths, Sentiment does too.

---

## How signals combine into "Is this harmful?"

The rules live in `backend/scoring.py`. The old formula (`0.25·clickbait + 0.35·toxicity +
0.2·neg_emotion + 0.2·fake_news > 0.6`) was removed: no single signal could add more than
0.35, so even a 100% toxic post was never flagged.

**A text is flagged when ANY flaggable signal reaches its own threshold, or the weighted
blend reaches `BLEND_THRESHOLD`.**

| Signal            | Flag threshold | Can flag alone? | Blend weight |
| ----------------- | -------------: | --------------- | -----------: |
| Toxicity          | 0.70 (Banglish 0.80) | yes       | 0.35 |
| Clickbait         | 0.80           | yes             | 0.25 |
| Fake news         | 0.80           | yes             | 0.20 |
| Negative emotion  | 0.75           | **no** (reported as `heavy_emotion`) | 0.20 |

- `BLEND_THRESHOLD = 0.65`, computed over the signals that are available (a skipped or
  unreliable signal is removed, weights re-normalised).
- The reported `score` is `max(blend, 0.9 × strongest flaggable signal)`.
- **Comments:** only toxicity and emotion count (clickbait/fake news make no sense on a
  one-line reply). **Banglish:** clickbait and fake news are dropped, and flagging needs a
  clearly strong single signal (no blend).
- Every flag carries human-readable `reasons`. A flag **with no reason** means it came from
  the blend alone.

**Known weakness:** the blend can still flag a harmless text when several mid-level scores
add up. The threshold was raised from 0.45 to 0.65 for this reason: a meme with toxicity 0.55 +
clickbait 0.47 + emotion 0.81 has a blend of 0.59, which was flagged (with no reason) at 0.45
and is **not** flagged at 0.65. The value is still a hand-picked guess; check it on posts you
labelled yourself.

---

## Limitations (good to know)

- **Public data ≠ Facebook.** Test-set numbers are upper bounds for real feeds.
- **Fake news is a style detector.** It cannot verify facts, and only runs on news-like
  text.
- **Images:** the extension reads page text only. A post whose text is inside an image
  (quote cards, news cards) has nothing to analyze and is counted as "too short".
- **Long posts:** the clickbait, emotion and toxicity models were trained on short texts
  (headlines, comments). Scores shift with length (one post scored clickbait 0.44 on its
  first sentence and 0.33 with two paragraphs).
- **Humour and context** (memes, sarcasm) are not understood; the models count words.
- **Weak classes:** Bangla emotion `fear` and `surprise`; Banglish models are only as
  good as their (noisy) datasets.
- **Code-mixing:** text that mixes Bangla and English in one sentence is routed by script
  share and can reach the "wrong" model.
- **Recall at the deployed thresholds is lower than at 0.50** (the app prefers fewer, more
  certain flags). Check `at_deployed_threshold` in each `metrics.json`.
- Models were chosen for a plain CPU. A transformer such as BanglaBERT would likely handle
  context better, but needs a GPU to train and more memory to serve.

---

## Planned: Scam Detection (6th signal, not started in code)

A 6th model, **scam detection**, is only an idea so far. There is **no scam code in this
repository** and nothing is wired into `main.py`. Planned features on top of TF-IDF: URL/shortlink presence, money and
currency mentions, urgency keywords, prize/lottery keywords, requests for personal info
(OTP, PIN, account number), and mentions of financial platforms (bKash, Nagad, Rocket,
banks) combined with suspicious verbs (blocked, verify, claim). If it is added, this
section, `BACKEND-API.md` and `BACKEND-FILES-EXPLAINED.md` will be updated.
