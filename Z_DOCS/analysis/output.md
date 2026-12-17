# Output (what FeedGuard actually produces)

This file shows the **real numbers** and the **real output shape** of FeedGuard. It does not
use rounded-up marketing numbers. Sources:

- model results: `Z_DOCS/figures/02_models/<model>/metrics.json` and `_summary.csv`
  (generated 2026-12-03 by `scripts/generate_reports.py` from the saved models and the
  clean test files);
- API output: read directly from `backend/main.py` and `backend/scoring.py`;
- on-screen output: `extensions/content.js` and the screenshots in `assets/`.

Read [`limitation.md`](./limitation.md) together with this file. Every number below comes from
**public datasets**, not from real Facebook feeds.

---

## 1. Model results

### 1.1 At the normal 0.50 cut-off (the usual "test accuracy")

| Model                      | Algorithm            | Test rows | Accuracy | Macro-F1 | ROC-AUC | Notes |
| -------------------------- | -------------------- | --------: | -------: | -------: | ------: | ----- |
| English fake news          | ANN (MLP)            |    12,626 |    0.933 |    0.932 |   0.982 | 45% of test rows are fake |
| Bangla fake news           | ANN (MLP)            |    10,630 |    0.960 |    0.919 |   0.971 | only 15% fake: **fake-class F1 = 0.861** is the fair number |
| English clickbait          | Logistic Regression  |     6,400 |    0.947 |    0.947 |   0.989 | headlines, 50/50 data |
| Bangla clickbait           | Random Forest        |     2,877 |    0.827 |    0.787 |   0.871 | unseen websites; clickbait-class precision 0.69, recall 0.70 |
| Bangla hate speech         | Logistic Regression  |     5,929 |    0.904 |    0.893 |   0.956 | hate-class F1 0.86 |
| Banglish toxicity          | Logistic Regression  |     1,517 |    0.935 |    0.935 |   0.985 | test set is 50% toxic by construction |
| Bangla emotion (6 classes) | Logistic Regression  |     3,788 |    0.629 |    0.516 |  (per class) | `fear` F1 0.28, `surprise` 0.31 |
| Banglish emotion (6 classes) | Logistic Regression |   11,616 |    0.593 |    0.590 |  (per class) | `anger` F1 0.47 |
| English emotion (6 classes) | Logistic Regression | HF test split | 0.89 | not recorded | not recorded | from the training script, not rebuilt by `generate_reports.py` |
| English toxicity           | `unitary/toxic-bert` (pretrained) | none | not measured here | – | – | no evaluation was done in this project |

### 1.2 At the thresholds the app really uses

The app does not flag at 0.50. It flags only above a higher score, so it flags **fewer** items
and is **more certain**, but it also **misses more**.

| Model              | Deployed threshold | Share of test rows flagged | Precision | Recall |
| ------------------ | -----------------: | -------------------------: | --------: | -----: |
| English fake news  | 0.80 | 44.0% | 0.938 | 0.911 |
| Bangla fake news   | 0.80 | 13.5% | 0.909 | 0.828 |
| English clickbait  | 0.80 | 37.6% | 0.992 | 0.746 |
| Bangla clickbait   | 0.80 |  9.4% | 0.933 | **0.313** |
| Bangla hate speech | 0.70 | 27.3% | 0.908 | 0.743 |
| Banglish toxicity  | 0.70 in the report (**the app uses 0.80**) | 42.5% | 0.988 | 0.837 |

How to read this honestly:

- These are still **test-set** values. On a real feed the share of harmful posts is much
  smaller than in these datasets (most are 30–50% positive), so **real precision will be
  lower** (more false alarms per flag).
- The Banglish row was produced with 0.70, but `scoring.py` uses 0.80. The real app numbers
  for Banglish are therefore not in the report yet.
- Fake-news precision and recall only apply to **news-like** text. Everything else is skipped.

### 1.3 Per-class results (multi-class and type models)

**Bangla emotion** (accuracy 0.629)

| Emotion  | Precision | Recall | F1   | Test rows |
| -------- | --------: | -----: | ---: | --------: |
| anger    | 0.77 | 0.73 | 0.75 | 968 |
| joy      | 0.76 | 0.63 | 0.69 | 1,502 |
| sadness  | 0.55 | 0.58 | 0.57 | 679 |
| love     | 0.46 | 0.56 | 0.50 | 446 |
| surprise | 0.23 | 0.46 | 0.31 | 147 |
| fear     | 0.23 | 0.35 | 0.28 | 46 |

**Banglish emotion** (accuracy 0.593)

| Emotion  | Precision | Recall | F1   | Test rows |
| -------- | --------: | -----: | ---: | --------: |
| joy      | 0.77 | 0.75 | 0.76 | 2,624 |
| surprise | 0.59 | 0.63 | 0.61 | 1,432 |
| fear     | 0.59 | 0.62 | 0.60 | 941 |
| sadness  | 0.58 | 0.54 | 0.56 | 2,424 |
| disgust  | 0.51 | 0.56 | 0.54 | 1,952 |
| anger    | 0.48 | 0.46 | 0.47 | 2,243 |

**Banglish toxic types** (used only to explain a flag; macro-F1 0.668)

| Type                | F1   | | Type            | F1   |
| ------------------- | ---: |-| --------------- | ---: |
| Vulgar-based        | 0.81 | | Political-Chaos | 0.75 |
| Religious-Hostility | 0.80 | | Sexual-based    | 0.74 |
| Race-based          | 0.75 | | Insult-based    | 0.55 |
| Threat-based        | 0.70 | | Loathe-based    | 0.49 |
| Troll-based         | 0.41 | |                 |      |

### 1.4 Graphs

For every model above, the folder `Z_DOCS/figures/02_models/<model>/` holds the confusion
matrices, ROC and precision-recall curves, score distribution, threshold analysis, per-class
metrics and accuracy-by-length graphs, plus `top_features.csv` and `metrics.json`. See
[`../EVALUATION-REPORTS.md`](../EVALUATION-REPORTS.md) for how to read them.

---

## 2. What the backend returns

One request: `POST /analyze/clickbait` (the name is historical; it runs **all** signals).

Input: `text`, `user_id`, `session_id`, optional `content_type` (`"post"` or `"comment"`).

| Output field        | Meaning |
| ------------------- | ------- |
| `score`             | `max(blend, 0.9 × strongest flaggable signal)`; for comments and Banglish only `0.9 × strongest` |
| `is_harmful`        | `true` if one flaggable signal passed its threshold, or (posts, non-Banglish) the blend reached 0.65 |
| `reasons[]`         | one entry per signal that passed its threshold: `type`, `score`, `label`. **Empty when the flag came from the blend alone** |
| `signals`           | the four numbers used: `toxicity`, `clickbait`, `negative_emotion`, `fake_news` |
| `lang`              | `bn`, `banglish` or `en` |
| `limited`           | `true` for Banglish (clickbait and fake news not used) |
| `content_type`      | `post` or `comment` |
| `heavy_emotion`     | `{emotion, score}` when a reliable negative emotion is ≥ 0.75, else `null`. **Never flags by itself** |
| `toxicity`, `clickbait`, `emotion`, `sentiment`, `fake_news` | the full result of each model (emotion has all class probabilities, `dominant_emotion`, `emotion_reliable`) |

Not in the response (even though `scoring.py` computes it): `suppressed_toxicity`.

What is **saved** in the database for each item (table `analyzed_posts`): `clickbait_score`,
`toxicity_score`, `emotion_label`, `sentiment_score`, `is_harmful`, ids and time. The text is
saved as an empty string; the fake-news score is **not** saved.

### Flag rules (current code)

| Signal           | Flags alone at | Blend weight | Posts | Comments | Banglish |
| ---------------- | -------------: | -----------: | :---: | :------: | :------: |
| Toxicity         | 0.70 (Banglish 0.80) | 0.35 | yes | yes | yes |
| Clickbait        | 0.80 | 0.25 | yes | no  | no |
| Fake news        | 0.80 | 0.20 | yes | no  | no |
| Negative emotion | never (note only, ≥ 0.75) | 0.20 | blend only | – | – |
| Blend            | 0.65 | – | yes | no | no |

Checked by running `scoring.py` with sample scores:

| Case (scores are made-up inputs) | Result |
| -------------------------------- | ------ |
| post, toxicity 0.72, nothing else high | flagged, score 0.648 |
| post, clickbait 0.84, nothing else high | flagged, score 0.756 |
| post, toxicity 0.55 + clickbait 0.47 + anger 0.81 (the old "meme" case) | **not** flagged, blend 0.59 (was flagged at the old 0.45 threshold) |
| Bangla post, clickbait 0.43, sadness 0.83 | not flagged, `heavy_emotion` = sadness 0.83 |
| Banglish comment, toxicity 0.75 with only a "Political-Chaos" type | not flagged (soft type suppressed) |

---

## 3. What the user sees

**On Facebook (extension)**

- A small pill at the bottom-left: `FeedGuard · N analyzed · M flagged`. Click it for the panel.
- The panel lists the last 50 items (kept only in the tab's memory). Each row shows the type
  (post/comment), `ok` or `FLAGGED xx%` or a note (`heavy: sadness`), four chips (Toxicity,
  Clickbait, Neg. emotion, Fake news; `n/a` when a signal does not apply), the language, the time.
  Clicking a row scrolls to that item.
- A flagged item gets a red outline, a red banner on top of it (with each reason and score) and a
  toast with a "Show me" button. For Banglish the banner says "Limited analysis (Banglish)".
- The toolbar icon shows the flagged count. A desktop notification appears at most once per
  30 seconds.

**On the dashboard** (`localhost:3000/dashboard`)

- Total analysed, flagged count, average screen time, "addiction risk" (= flagged ÷ analysed),
  mood trend, a mood chart, a screen-time chart and a list of recent sessions.
- Echo-chamber score is always 0 (not built). The mood chart is empty unless mood rows are
  added by hand.

---

## 4. Observed examples (from the README screenshots)

These are single observations, **not a test**.

| Observation | What it shows |
| ----------- | ------------- |
| A Bangla post (title about Newton's third law) showed `heavy: sadness`, negative emotion 83%, toxicity 3%, clickbait 43% | The emotion model reads words, not meaning: a physics headline was read as sad. It was not flagged, which is the intended safety behaviour |
| Two ordinary English posts showed clickbait 35% | English clickbait gives non-zero scores to normal headlines; the 0.80 threshold keeps them unflagged |
| Fake news chip shows `n/a` on all visible rows | Those posts were not news-like or were too short, so the fake-news model was skipped |
| Terminal screenshot: a casual gaming post with clickbait 0.84 printed `harmful=False` | The screenshot is from an older build. With today's `scoring.py` a post with clickbait ≥ 0.80 **is** flagged. It also shows that casual posts can reach a high clickbait score |
| Panel header `13 analyzed · 1 flagged` | A flagged rate of about 8% in this small live sample, far too small to say anything about accuracy |

---

## 5. What these numbers do **not** mean

- They do not say how often FeedGuard is right on **your** Facebook feed. That was never measured.
- They do not mean a flagged post is false, hateful or dangerous. A flag means "a model score
  passed a hand-chosen threshold".
- No flag does **not** mean a post is safe: images, video, short text, Banglish clickbait and
  non-news fake claims are not checked.
- The numbers are not comparable across models: different data, sizes, class balance and splits.

---

## 6. How to reproduce the numbers

All commands are run from `backend/` (see [`../SETUP-GUIDE.md`](../SETUP-GUIDE.md), part C):

```bash
python prepare_all.py --data-dir data --out-dir data/clean   # clean the data and make train/test files
python train_fake_news_en.py                                  # ... and the other train_*.py scripts
python ../scripts/generate_reports.py                         # writes graphs + metrics.json to ../Z_DOCS/figures
python test_pipeline.py                                       # prints every signal for sample texts
```
