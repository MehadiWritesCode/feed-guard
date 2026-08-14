# About the AI Models

FeedGuard uses **4 signals** to decide if a Facebook post is harmful. Three come from models, one is calculated from another model's output. This doc explains each one simply — what it does, where it came from, and how accurate it is.

---

## Quick Summary

| Model     | What it detects                           | Type                    | Accuracy                        |
| --------- | ----------------------------------------- | ----------------------- | ------------------------------- |
| Toxicity  | Hate speech, insults, threats             | Pretrained (downloaded) | — (public benchmark model)      |
| Clickbait | Sensational/misleading headlines          | **Trained by me**       | 95%                             |
| Emotion   | Joy, sadness, anger, fear, love, surprise | **Trained by me**       | 89%                             |
| Sentiment | Positive / Negative / Neutral             | Calculated from Emotion | — (no separate training needed) |

---

## 1. Toxicity Detection

**What it does:** Reads a post and checks how toxic, insulting, obscene, or threatening it sounds.

**Model used:** `unitary/toxic-bert` — a ready-made model downloaded from HuggingFace. It was already trained by someone else on a large dataset of online comments (the Jigsaw Toxic Comments dataset).

**Why pretrained:** Training a toxicity model from scratch would need millions of labeled examples and much more time than a course project allows. Using an existing, well-tested model here is normal practice — the important skill is knowing how to plug it in correctly, not retraining it.

**Output example:**

```json
{
  "toxic": 0.82,
  "insult": 0.61,
  "threat": 0.05,
  "toxicity_score": 0.82
}
```

---

## 2. Clickbait Detection ⭐ (Self-Trained)

**What it does:** Reads a headline/post and predicts how likely it is to be "clickbait" — a sensational title designed to trick people into clicking (e.g. "You Won't Believe What Happened Next...").

**Dataset used:** [Clickbait Dataset (Kaggle)](https://www.kaggle.com/datasets/amananandrai/clickbait-dataset) — about 32,000 headlines, each labeled clickbait (1) or not clickbait (0).

**How it was built (from scratch, by me):**

1. Downloaded the dataset
2. Converted each headline into numbers using **TF-IDF** (a way of turning words into a format a model can understand — it weighs words by how important/unusual they are in a sentence)
3. Trained a **Logistic Regression** model — a simple, explainable machine learning algorithm — to learn the pattern between headline wording and the clickbait label
4. Tested it on data it had never seen before (20% held back for testing)

**Result:**

```
Accuracy: 95%
Precision: 0.93–0.97
Recall: 0.93–0.97
```

This means the model correctly identifies clickbait vs. normal headlines about 95 times out of 100.

**Why this approach:** TF-IDF + Logistic Regression is fast, doesn't need a GPU, is easy to explain in a report, and gets strong results for a text classification task like this — no need for a huge deep learning model here.

---

## 3. Emotion Detection ⭐ (Self-Trained)

**What it does:** Reads a post and predicts the dominant emotion it expresses — sadness, joy, love, anger, fear, or surprise.

**Dataset used:** [dair-ai/emotion](https://huggingface.co/datasets/dair-ai/emotion) — about 20,000 English tweets, each labeled with one of 6 emotions.

**How it was built:** Same method as the clickbait model — TF-IDF to turn text into numbers, then a Logistic Regression model trained on the labeled tweets.

**Result:**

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

Common emotions (sadness, joy, anger, fear) are detected very well. Rare emotions in the dataset (love, surprise) are a bit weaker — this is normal when a dataset has fewer examples of those categories.

**Why this matters for FeedGuard:** Posts that trigger strong negative emotions (anger, fear, sadness) are more likely to be manipulative or harmful to someone's mental health, so this feeds into the harmful-content decision.

---

## 4. Sentiment (Derived, Not a Separate Model)

**What it does:** Says whether a post feels overall positive, negative, or neutral.

**Why no new model was trained:** Sentiment is really just a simpler version of emotion. Since the Emotion model already tells us how much joy/love (positive) vs. sadness/anger/fear (negative) is in a post, we don't need to train a whole new model for something the Emotion model already knows. Sentiment is just calculated from Emotion's output:

```
positive = joy + love
negative = sadness + anger + fear
→ whichever is bigger decides the sentiment label
```

This avoids wasting time training a model on a signal that's already available — a deliberate design choice, not a missing feature.

---

## How They Combine Into "Is This Harmful?"

Each analyzed post gets a final harmful score, calculated as a weighted mix of the three model scores:

```
harmful_score = (0.3 × clickbait_score)
              + (0.4 × toxicity_score)
              + (0.3 × negative_emotion_score)

is_harmful = harmful_score > 0.6
```

Toxicity is weighted highest because it's the most directly harmful signal. This formula is simple on purpose — it's easy to explain, easy to tune, and easy to defend compared to a "black box" combined model.

---

## Limitations (Good to Know)

- All models are trained on **English text only**. Bangla or mixed Bangla-English posts won't be analyzed accurately yet.
- The Emotion model is a bit less confident on "love" and "surprise" — smaller categories in the training data.
- Everything runs on a normal CPU (no GPU) — this kept model choices lightweight on purpose.
