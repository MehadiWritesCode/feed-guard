# Training Guide (clean data → models → reports)

How to rebuild the AI models from scratch, in the right order. Everything is run from
the `backend/` folder. You do **not** need this to run the app if the `.pkl` files are
already in `backend/models/` (see `SETUP-GUIDE.md`).

---

## 0. One-time setup

```bash
cd backend
pip install -r requirements.txt
pip install matplotlib openpyxl      # matplotlib: report graphs, openpyxl: reads the .xlsx datasets
```

Put the raw datasets under `backend/data/` as shown in `DATA-PIPELINE.md`.

## 1. Back up the current models

Training **overwrites** the `.pkl` files. Keep a copy first (Windows PowerShell):

```powershell
mkdir backup_old
copy models\*.pkl backup_old\
copy train_*.py backup_old\
copy models\bn_text_utils.py backup_old\
copy models\fake_news.py backup_old\
```

`backup_old/` is listed in `.gitignore`; do not commit it.

## 2. Clean the data

```bash
python prepare_all.py --data-dir data --out-dir data/clean
```

Read the output: every dataset must show `leak=0`. Before training fake news Bangla,
look at a few headlines of labels 0, 1, 2 and 3 and set `--fake-labels-bn` if your idea of
"fake" differs from the default `0,1,2`. Details: `DATA-PIPELINE.md`.

## 3. Train

| Script                         | Reads                                   | Writes (in `models/`)                                             | Picks winner by |
| ------------------------------ | --------------------------------------- | ----------------------------------------------------------------- | --------------- |
| `train_fake_news_en.py`        | `data/clean/fakenews_en_*.csv`          | `fake_news_{model,vectorizer,model_name}_en.pkl`                  | accuracy        |
| `train_fake_news_bn.py`        | `data/clean/fakenews_bn_*.csv`          | `fake_news_{model,vectorizer,model_name,threshold}_bn.pkl`        | fake-class F1   |
| `train_clickbait.py`           | `data/clean/clickbait_en_*.csv`         | `clickbait_{model,vectorizer}.pkl` (single Logistic Regression)   | —               |
| `train_clickbait_bn.py`        | `data/clean/clickbait_bn_*.csv`         | `clickbait_{model,vectorizer,model_name}_bn.pkl`                  | macro-F1        |
| `train_emotion_bn.py`          | `data/clean/emotion_bn_*.csv`           | `emotion_{model,vectorizer,labels,model_name}_bn.pkl`             | macro-F1        |
| `train_toxicity_bn.py` (hate)  | `data/clean/hate_bn_*.csv`              | `toxicity_{model,vectorizer,model_name}_bn.pkl`                   | accuracy        |
| `train_toxicity_banglish.py`   | `data/banglish_toxicity/Banglish.xlsx`  | `toxicity_{model,types_model,vectorizer,labels}_banglish.pkl`     | —               |
| `train_emotion_banglish.py`    | `data/bangla_banglish_emotion/*.xlsx`   | `emotion_{model,vectorizer,labels}_banglish.pkl` + `data/suspect_labels.csv` | — |
| `train_emotion.py` (English)   | downloads `dair-ai/emotion`             | `emotion_{model,vectorizer,labels}.pkl`                           | —               |

```bash
python train_fake_news_en.py
python train_fake_news_bn.py
python train_clickbait.py
python train_clickbait_bn.py
python train_emotion_bn.py
python train_toxicity_bn.py
```

The slow part is the model comparison: the scripts train 7–9 algorithms and keep the best.
Typical single-algorithm times on a normal laptop CPU: Gradient Boosting on Bangla emotion
≈ 9 min, ANN (MLP) on Bangla fake news ≈ 5 min, Random Forest ≈ 1–2 min, everything else
seconds. Plan **1.5–4 hours** for all six; start them and let them run.

### Rules that prevent subtle bugs

- **Retrain all four Bangla models together** (fake news, clickbait, emotion, hate)
  whenever `bn_text_utils.py` or the tokenizer settings change. Old Bangla `.pkl` files
  only match the old cleaner.
- Bangla word vectorizers must keep `token_pattern=r"\S+"`.
- Models that output class probabilities must be saved together with their label order
  (`model.classes_`). `train_emotion_bn.py` does this; never hard-code the order.
- Fake-news models keep the convention `0 = fake, 1 = real`. The scripts flip the clean
  labels for you.
- Do not select a model by accuracy on imbalanced data; the scripts use F1 on purpose.

## 4. Quick sanity check (no server needed)

```bash
python -c "from models.emotion import predict; r=predict('আজ আমার মন খুব খারাপ'); print(r['dominant_emotion'], r['emotion_confidence'])"
python -c "from models.emotion import predict; r=predict('এই বালের সরকারকে ফাঁসি দেওয়া উচিত'); print(r['dominant_emotion'], r['emotion_confidence'])"
python -c "from models.clickbait import predict; print(predict('এই ভিডিও দেখলে আপনি চমকে যাবেন, কেউ জানে না এই রহস্য'))"
python -c "from models.toxicity import predict; print(predict('তুই একটা পাগল, চুপ কর'))"
python test_pipeline.py        # the full scoring pipeline on sample texts, shows every signal
```

Expected: sadness for the first, anger for the second, a clickbait score well above 0.5,
a toxicity score above 0.5. The fake-news model has a gate; use a text with two news cues
(for example "পুলিশ জানিয়েছে … গ্রেপ্তার …", 15+ words).

## 5. Generate the graphs

```bash
python ../scripts/generate_reports.py                      # all models
python ../scripts/generate_reports.py --only emotion_bn    # one model
```

See `EVALUATION-REPORTS.md`.

## 6. Restart and test on real posts

Stop and start the backend so the new models load, then scroll a Facebook feed with the
extension. Open the panel and look at the `reasons` of each flag. Collect posts that look
wrong and note the text and the scores; they are the best material for the next round.

## 7. Git hygiene

- Do **not** commit `.pkl` files (`backend/models/*.pkl` is ignored) or `data/`.
- Do **not** commit `.env` files; they hold your database keys. If a `.env` was ever
  committed, remove it from tracking (`git rm --cached .env backend/.env`), add it to
  `.gitignore`, and **rotate the keys**: the old commits still contain them.
- Keep the trained models somewhere safe outside git (cloud drive, GitHub Release),
  otherwise a new computer means hours of retraining.

## When something looks wrong

| Symptom                                           | Check                                                    |
| ------------------------------------------------- | -------------------------------------------------------- |
| `ModuleNotFoundError: matplotlib` / `openpyxl`    | `pip install matplotlib openpyxl`                        |
| `ArrowInvalid … invalid escape sequence: \u`      | old script with a pandas regex on Bangla ranges, use the current ones (`TROUBLESHOOTING.md`) |
| Emotion names look swapped                        | `emotion_labels_bn.pkl` order vs `model.classes_` (`DATA-PIPELINE.md`) |
| Fake news returns `not_news_like`                 | normal for ordinary posts (needs 2 news cues, 15+ words) |
| Reports say `AUC < 0.5`                           | labels are inverted somewhere, check the label conventions |
