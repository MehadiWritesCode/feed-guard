# About the AI Models

FeedGuard uses **5 signals** to decide if a Facebook post is harmful. Four come from
trained models, one (Sentiment) is calculated from another model's output. Every
signal except Sentiment has **two versions** — one for English text, one for Bangla
text — and the backend picks the right one automatically by checking the script of
the text (Bangla Unicode block: U+0980–U+09FF).

This doc explains each one simply — what it does, where it came from, and how
accurate it is.

---

## Quick Summary

| Model     | What it detects                           | English                                            | Bangla                          |
| --------- | ----------------------------------------- | -------------------------------------------------- | ------------------------------- |
| Toxicity  | Hate speech, insults, threats             | Pretrained (`unitary/toxic-bert`)                  | Self-trained (TF-IDF word+char) |
| Clickbait | Sensational/misleading headlines          | Self-trained (TF-IDF)                              | Self-trained (TF-IDF word+char) |
| Emotion   | Joy, sadness, anger, fear, love, surprise | Self-trained (TF-IDF)                              | Self-trained (TF-IDF word+char) |
| Fake News | How likely a post is false/misleading     | Self-trained (TF-IDF)                              | Self-trained (TF-IDF)           |
| Sentiment | Positive / Negative / Neutral             | Calculated from Emotion — no separate model needed |

> Exact accuracy numbers per model are printed when you run each `train_*.py`
> script. Fill in your own latest numbers here once training is done — see the
> placeholders marked `[TODO]` below.

---

## 1. Toxicity Detection

**What it does:** Reads a post and checks how toxic, insulting, obscene, or
threatening it sounds.

**English model:** `unitary/toxic-bert` — a ready-made model downloaded from
HuggingFace. It was already trained by someone else on a large dataset of online
comments (the Jigsaw Toxic Comments dataset). No training needed on our side, no
`.pkl` file — it downloads itself the first time the backend starts.

**Bangla model:** Self-trained. Text is normalized (`bn_text_utils.py` — removes
URLs, strips punctuation except Bangla characters, collapses repeated letters), then
turned into two sets of numbers: word-level TF-IDF and character-level TF-IDF
(character-level helps catch spelling variations common in informal Bangla). Both
are combined and fed into a classifier trained to tell hate speech apart from normal
text.

**Output example (English):**

```json
{
  "toxic": 0.82,
  "severe_toxic": 0.4,
  "obscene": 0.61,
  "threat": 0.05,
  "insult": 0.55,
  "identity_hate": 0.1,
  "toxicity_score": 0.82
}
```

**Output example (Bangla):** Same shape, but the Bangla model is binary
(hate / not-hate), so only `toxic` and `toxicity_score` are filled in — the other
English-only sub-categories stay at `0`.

---

## 2. Clickbait Detection ⭐ (Self-Trained, both languages)

**What it does:** Reads a headline/post and predicts how likely it is to be
"clickbait" — a sensational title designed to trick people into clicking.

**English dataset:** [Clickbait Dataset (Kaggle)](https://www.kaggle.com/datasets/amananandrai/clickbait-dataset)
— about 32,000 headlines, each labeled clickbait (1) or not clickbait (0).

**English method:** TF-IDF → Logistic Regression, tested on 20% held-back data.

**Bangla method:** Same word+char TF-IDF approach as Bangla Toxicity, trained on a
Bangla clickbait dataset (BanglaBait-style). Same normalization pipeline
(`bn_text_utils.py`), so training and live prediction stay consistent.

**Result (English):**

```
Accuracy: 95%
Precision: 0.93–0.97
Recall: 0.93–0.97
```

**Result (Bangla):** `[TODO — fill in from your latest train_clickbait_bn.py run]`

---

## 3. Emotion Detection ⭐ (Self-Trained, both languages)

**What it does:** Reads a post and predicts the dominant emotion it expresses —
sadness, joy, love, anger, fear, or surprise.

**English dataset:** [dair-ai/emotion](https://huggingface.co/datasets/dair-ai/emotion)
— about 20,000 English tweets, each labeled with one of 6 emotions.

**English method:** TF-IDF → Logistic Regression.

**Bangla method:** Word+char TF-IDF (same shared pipeline as Bangla Clickbait and
Bangla Toxicity), trained on a Bangla emotion dataset (EmoNoBa-style).

**Result (English):**

```
Overall Accuracy: 89%

              precision  recall  f1-score
sadness         0.92      0.94     0.93
joy             0.86      0.96     0.91
love            0.83      0.65     0.73
anger           0.92      0.83     0.87
fear            0.90      0.86     0.88
surprise        0.94      0.52     0.67
```

**Result (Bangla):** `[TODO — fill in from your latest train_emotion_bn.py run]`

**Why this matters for FeedGuard:** Posts that trigger strong negative emotions
(anger, fear, sadness) are more likely to be manipulative or harmful to someone's
mental health, so `negative_emotion_score` (anger + fear + sadness) feeds directly
into the harmful-content decision.

---

## 4. Fake News Detection ⭐ (Self-Trained, both languages)

**What it does:** Reads a post and estimates the probability that it is fake or
misleading, as opposed to real reporting.

**English dataset:** [WELFake Dataset](https://zenodo.org/record/4561253) — news
articles labeled real (1) or fake (0).

**Bangla dataset:** A labeled Bangla fake-news dataset (title + text, same 0/1
convention).

**Method (both languages):** `train_fake_news_en.py` and `train_fake_news_bn.py`
each compare **7 different classical ML models** on the same TF-IDF features —
Logistic Regression, KNN, Naive Bayes, Decision Tree, SVM, ANN (MLP), and Random
Forest — then automatically keep whichever one scored highest on the held-out test
set. If the winning model doesn't natively output a probability (like `LinearSVC`),
it's calibrated with `CalibratedClassifierCV` so it can still return a 0–1 score.

**Which model actually won (from the saved `*_model_name_*.pkl` files):**

| Language | Winning model           |
| -------- | ----------------------- |
| English  | Random Forest (Bagging) |
| Bangla   | ANN (MLP)               |

**Result:** `[TODO — fill in accuracy/precision/recall from your latest runs]`

**Important behavior detail:** Very short text (under 15 words for English; the
Bangla script has its own similar guard) is skipped — a one-line caption or meme
isn't a "news article", so TF-IDF has too little signal to trust a score on it. In
that case `fake_news_score` is returned as `0.0` with a note, rather than a made-up
number.

**Note:** `fake_news_score` is used in the harmful-score formula, but unlike the
other 3 model scores, it is **not saved into the `analyzed_posts` table** — it is
recalculated fresh on every request (see `main.py`).

---

## 5. Sentiment (Derived, Not a Separate Model)

**What it does:** Says whether a post feels overall positive, negative, or neutral.

**Why no new model was trained:** Sentiment is really just a simpler version of
emotion. Since the Emotion model already tells us how much joy/love (positive) vs.
sadness/anger/fear (negative) is in a post, we don't need to train a whole new model
for something the Emotion model already knows — and since Emotion already has a
working English + Bangla split, Sentiment gets bilingual support "for free". It is
calculated as:

```
positive = joy + love
negative = sadness + anger + fear
neutral  = surprise
→ whichever group is biggest decides the sentiment label
```

---

## How They Combine Into "Is This Harmful?"

Each analyzed post gets a final harmful score, calculated as a weighted mix of 4 of
the 5 signals (Sentiment itself isn't in the formula — it feeds into
`negative_emotion_score`, which is):

```
harmful_score = (0.25 × clickbait_score)
              + (0.35 × toxicity_score)
              + (0.2  × negative_emotion_score)
              + (0.2  × fake_news_score)

is_harmful = harmful_score > 0.6
```

Toxicity is still weighted highest because it's the most directly harmful signal.
This formula is simple on purpose — easy to explain, easy to tune, and easy to
defend compared to a "black box" combined model.

---

## Planned: Scam Detection (6th signal, in progress)

A 6th self-trained model — **scam detection** — is currently being built as a course
project extension on top of the original 5 signals. It is trained separately in
Google Colab (multiple classical ML models compared, same rigor as the Fake News
models above) and is **not wired into `main.py` yet**.

Planned engineered features on top of TF-IDF: URL/shortlink presence, money/currency
mentions, urgency keywords, prize/lottery keywords, requests for personal info (OTP,
PIN, account number), and mentions of financial platforms (bKash/Nagad/Rocket/bank
names) combined with suspicious verbs (blocked/verify/claim).

Once training is complete, this section will be filled in with the same
dataset/method/accuracy breakdown as the other models, and `BACKEND-API.md` /
`BACKEND-FILES-EXPLAINED.md` will be updated to reflect the new `scam.py` model
file and the updated harmful-score formula.

---

## Limitations (Good to Know)

- Bangla and English are both supported, but a post that mixes both languages
  heavily in a single sentence (code-switching) is routed by whichever script makes
  up more than 30% of the letters — very short or heavily-mixed text can go to the
  "wrong" model.
- The Emotion model is a bit less confident on "love" and "surprise" — smaller
  categories in the training data (English numbers above; check your Bangla run for
  the same pattern).
- Everything runs on a normal CPU (no GPU) — this kept model choices lightweight on
  purpose.
- `fake_news_score` is skipped (returned as `0.0`) for very short text, since
  TF-IDF has too little signal to work with on a one-line post.
