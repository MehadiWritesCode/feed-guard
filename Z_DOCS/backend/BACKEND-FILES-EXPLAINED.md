# 04 — Backend Files Explained

This doc walks through **every file** inside `/backend`, one by one, in simple English.

```
backend/
├── config.py
├── database.py
├── main.py
├── scoring.py                     (decides what gets flagged, and why)
├── requirements.txt
├── prepare_all.py                 (cleans every dataset -> data/clean/)
├── data_audit.py                  (audit report for one dataset)
├── generate_reports.py            (graphs + metrics for every model)
├── evaluate.py                    (legacy evaluator, see below)
├── test_pipeline.py, test_gate.py (quick manual checks, no server needed)
├── train_clickbait.py
├── train_clickbait_bn.py
├── train_emotion.py
├── train_emotion_bn.py
├── train_emotion_banglish.py
├── train_fake_news_en.py
├── train_fake_news_bn.py
├── train_toxicity_bn.py
├── train_toxicity_banglish.py
├── data/                          (gitignored — not in a fresh clone/zip)
│   └── clean/                     (written by prepare_all.py)
├── backup_old/                    (your own .pkl backup, gitignored)
├── eval_outputs/                  (legacy graphs; now moved to Z_DOCS/figures/)
└── models/
    ├── _init_.py└── models/
    ├── _init_.py
    ├── bn_text_utils.py
    ├── clickbait.py
    ├── clickbait_model.pkl
    ├── clickbait_vectorizer.pkl
    ├── clickbait_model_bn.pkl
    ├── clickbait_vectorizer_bn.pkl
    ├── clickbait_model_name_bn.pkl
    ├── emotion.py
    ├── emotion_model.pkl
    ├── emotion_vectorizer.pkl
    ├── emotion_labels.pkl
    ├── emotion_model_bn.pkl
    ├── emotion_vectorizer_bn.pkl
    ├── emotion_labels_bn.pkl
    ├── emotion_model_name_bn.pkl
    ├── fake_news.py
    ├── fake_news_model_en.pkl
    ├── fake_news_vectorizer_en.pkl
    ├── fake_news_model_name_en.pkl
    ├── fake_news_model_bn.pkl
    ├── fake_news_vectorizer_bn.pkl
    ├── fake_news_model_name_bn.pkl
    ├── fake_news_threshold_bn.pkl
    ├── sentiment.py
    ├── toxicity.py
    ├── toxicity_model_bn.pkl
    ├── toxicity_vectorizer_bn.pkl
    ├── toxicity_model_name_bn.pkl
    ├── toxicity_model_banglish.pkl
    ├── toxicity_types_model_banglish.pkl
    ├── toxicity_vectorizer_banglish.pkl
    ├── toxicity_labels_banglish.pkl
    ├── emotion_model_banglish.pkl
    ├── emotion_vectorizer_banglish.pkl
    └── emotion_labels_banglish.pkl
```

> ⚠️ **`.pkl` files are gitignored** (`backend/models/*.pkl` in the root
> `.gitignore`). If you get this project as a zip export instead of a real
> `git clone`, some or all of these `.pkl` files may be missing even though the
> `.py` code that expects them is present. Missing model files don't crash the
> server — each model wrapper catches the load error and quietly falls back to a
> `0.0` score instead. Always double-check `backend/models/` actually has every
> `.pkl` file listed above before assuming a language/signal isn't working. See
> `TROUBLESHOOTING.md`.

---

## `config.py`

**Purpose:** Loads settings from a `.env` file (a hidden file with secret values, not
included in the zip for security reasons) into Python variables.

**What it does, line by line:**

- Loads the `.env` file with `load_dotenv()`.
- Reads `API_PORT` (defaults to `8000` if not set).
- Reads `API_HOST` (defaults to `0.0.0.0`, meaning "accept connections from anywhere").
- Reads `SUPABASE_URL` and `SUPABASE_KEY` — the address and secret key needed to
  connect to the Supabase database.

**You need to create your own `.env` file** with these 2 values before the backend
will run — see `SETUP-GUIDE.md`.

---

## `database.py`

**Purpose:** Creates one shared connection to the Supabase database that other files
can reuse.

**What it does:**

- Checks that `SUPABASE_URL` and `SUPABASE_KEY` were actually loaded — if either is
  missing, it stops the program with a clear error message instead of failing later
  with a confusing one.
- Creates a `supabase` client object.
- Exposes a `get_supabase()` function so other files can grab this same connection.

> 💡 Interesting detail: `main.py` actually creates its **own separate** Supabase
> client instead of importing `get_supabase()` from this file. Both connect to the
> same database, so it still works — but it means the connection is set up twice in
> two different places. This is a small inconsistency, not a bug.

---

## `main.py`

**Purpose:** This is the heart of the backend — the FastAPI web server. It defines
every API endpoint (see `BACKEND-API.md` for the full list of endpoints and what
each one does).

**High-level structure of this file:**

1. Imports FastAPI, Supabase, and the 5 model files (`toxicity`, `clickbait`,
   `emotion`, `sentiment`, `fake_news`).
2. Sets up CORS (Cross-Origin Resource Sharing) to allow requests from any website —
   this is needed because the Chrome extension and the dashboard both call this API
   from a different address than the backend itself.
3. Defines each endpoint as a Python function with a `@app.get(...)` or
   `@app.post(...)` decorator above it (a decorator is a line starting with `@` that
   tells FastAPI "this function handles requests to this URL").
4. At the bottom, if you run `python main.py` directly, it starts the server using
   `uvicorn` (the program that actually listens for web requests) on port 8000.

**Error handling pattern used throughout:** almost every endpoint is wrapped in a
`try / except` block. If anything goes wrong, it prints a `❌ Error:` message to the
console and returns an HTTP 400 error with a description — this makes debugging
easier when reading the terminal.

---

## `scoring.py`

**Purpose:** turns the four model scores into the final decision: flagged or not, with a
list of reasons. `main.py` calls `score_post(tox, cb, emo, fn, lang, content_type)` for
every request.

**Rules (all tunable at the top of the file):**

- Flag if **any** of toxicity (≥ 0.70, Banglish 0.80), clickbait (≥ 0.80) or fake news
  (≥ 0.80) reaches its own threshold, **or** the weighted blend reaches
  `BLEND_THRESHOLD` (0.45). Blend weights: toxicity 0.35, clickbait 0.25, negative
  emotion 0.20, fake news 0.20, re-normalised over the signals that are available.
- Negative emotion never flags on its own; it is returned as `heavy_emotion`.
- `content_type = "comment"`: only toxicity and emotion count. `lang = "banglish"`: the
  clickbait and fake-news signals are dropped and only a clearly strong single signal
  flags (no blend). Banglish "soft" toxic types (trolling, political chaos) do not flag
  unless `FLAG_SOFT_TOXIC_TYPES=1`.
- A skipped fake-news score or an unreliable emotion does not drag the blend down.
- The returned `score` is `max(blend, 0.9 × strongest flaggable signal)`; `reasons` lists
  every signal that crossed its threshold. A flag without reasons came from the blend.

The old formula (`... > 0.6`) is gone: no single signal could add more than 0.35, so even
a 100% toxic post was never flagged.

---

## `requirements.txt`

**Purpose:** Lists every Python package the backend needs, with exact or minimum
versions. Installed with:

```
pip install -r requirements.txt
```

| Package         | What it's for                                                                                     |
| --------------- | ------------------------------------------------------------------------------------------------- |
| `fastapi`       | The web framework that defines the API endpoints                                                  |
| `uvicorn`       | The server that actually runs FastAPI and listens for requests                                    |
| `pydantic`      | Used by FastAPI to validate request/response data                                                 |
| `python-dotenv` | Loads the `.env` file into environment variables                                                  |
| `supabase`      | The Python client library to talk to the Supabase database                                        |
| `transformers`  | HuggingFace library — used to load the pretrained toxicity model                                  |
| `torch`         | PyTorch — the deep learning engine the toxicity model runs on                                     |
| `scikit-learn`  | Used to build and run every self-trained model (clickbait, emotion, fake news, toxicity_bn)       |
| `joblib`        | Used to save/load the trained `.pkl` model files                                                  |
| `pandas`        | Used to read every training CSV file                                                              |
| `datasets`      | HuggingFace library — used to download the English emotion training dataset                       |
| `PyJWT`         | For decoding JSON Web Tokens (imported but not actively used for auth checks in the current code) |

---

## Training scripts (`train_*.py`)

These are all **one-time, manual scripts**: you run each one yourself with
`python train_xxx.py` to (re)build a model. None of them run automatically when the
server starts. Every one of them saves its output straight into `backend/models/`.
The full procedure is in `TRAINING-GUIDE.md`.

| Script                       | Builds                              | Reads                                       |
| ---------------------------- | ----------------------------------- | ------------------------------------------- |
| `train_clickbait.py`         | English clickbait model             | `data/clean/clickbait_en_{train,test}.csv`  |
| `train_clickbait_bn.py`      | Bangla clickbait model              | `data/clean/clickbait_bn_{train,test}.csv`  |
| `train_emotion.py`           | English emotion model               | downloads `dair-ai/emotion` automatically   |
| `train_emotion_bn.py`        | Bangla emotion model                | `data/clean/emotion_bn_{train,test}.csv`    |
| `train_emotion_banglish.py`  | Banglish emotion model              | `data/bangla_banglish_emotion/*.xlsx`       |
| `train_fake_news_en.py`      | English fake news model             | `data/clean/fakenews_en_{train,test}.csv`   |
| `train_fake_news_bn.py`      | Bangla fake news model              | `data/clean/fakenews_bn_{train,test}.csv`   |
| `train_toxicity_bn.py`       | Bangla hate/toxicity model          | `data/clean/hate_bn_{train,test}.csv`       |
| `train_toxicity_banglish.py` | Banglish toxicity (binary + types)  | `data/banglish_toxicity/Banglish.xlsx`      |

The `data/clean/` files come from `prepare_all.py` (see `DATA-PIPELINE.md`). Each script
stops with a clear error telling you what to run or download if an input file is missing.

**`train_clickbait.py` / `train_emotion.py` (English, single-model):** train one
`TfidfVectorizer` + `LogisticRegression` pair directly, print an accuracy report, and
save `_model.pkl` / `_vectorizer.pkl` (+ `_labels.pkl` for emotion).

**`train_clickbait_bn.py` / `train_emotion_bn.py` / `train_toxicity_bn.py` (Bangla):**
all three share the same pattern:

1. Load the already-cleaned train and test files from `data/clean/`. The text was cleaned
   with the same rules as `models/bn_text_utils.py`, so training and live prediction see
   identical text (no train/serve skew).
2. Build **two** TF-IDF vectorizers, one word-level (`token_pattern=r"\S+"`, because the
   default pattern cuts Bangla words at vowel signs) and one character-level, and combine
   them with `hstack`. Character n-grams catch misspellings and informal writing.
3. Compare several classical models (Logistic Regression, KNN, Naive Bayes, Decision Tree,
   SVM, ANN/MLP, Random Forest, AdaBoost, Gradient Boosting) on the combined features.
4. Keep the winner, **chosen by macro-F1** for clickbait and emotion (accuracy for the hate
   model), and save it, the `(word_vectorizer, char_vectorizer)` tuple, and the winner's
   name. `train_emotion_bn.py` also saves `emotion_labels_bn.pkl` as the model's own
   `classes_`.

**`train_fake_news_en.py` / `train_fake_news_bn.py`:** train and compare **7 models**
(Logistic Regression, KNN, Naive Bayes, Decision Tree, SVM, ANN/MLP, Random Forest) on
the same word TF-IDF features, calibrate the winner with `CalibratedClassifierCV` if it
has no `predict_proba`, and save it. The Bangla one picks the winner by **fake-class F1**
(the data is 85% real) and also saves `fake_news_threshold_bn.pkl`, a tuned threshold;
`models/fake_news.py` does **not** use it (flagging uses 0.80 from `scoring.py`). Both
scripts flip the `data/clean` label (`1 = fake`) to the saved-model convention
`0 = fake, 1 = real`.

**`train_toxicity_banglish.py` / `train_emotion_banglish.py`:** read their `.xlsx` file,
de-duplicate, split 85/15 with `random_state=42`, and fit word + character TF-IDF with
Logistic Regression. The toxicity script also trains a one-vs-rest multi-label model for
the 9 toxic types. The emotion script writes `data/suspect_labels.csv`, rows where a
cross-validated model strongly disagrees with the given label, to review by hand.

---

## Data and reporting scripts

| Script                | What it does                                                                             | Doc                    |
| --------------------- | ---------------------------------------------------------------------------------------- | ---------------------- |
| `prepare_all.py`      | cleans all datasets, removes duplicates and label conflicts, writes leak-free train/test | `DATA-PIPELINE.md`     |
| `data_audit.py`       | audit report (and cleaned copy) for one dataset                                          | `DATA-PIPELINE.md`     |
| `generate_reports.py` | confusion matrices, ROC/PR curves, threshold analysis, metrics per model → `Z_DOCS/figures/` | `EVALUATION-REPORTS.md` |
| `evaluate.py`         | the original evaluator. It re-splits the raw data by itself, so its numbers no longer match the clean test sets. Keep for reference only | — |
| `test_pipeline.py`    | runs the whole scoring pipeline on sample texts without the extension or database        | `TRAINING-GUIDE.md`    |

---

## `models/` folder

This folder has two kinds of files:

- **`.py` files** — the code that _loads_ a trained model and uses it to make
  predictions on new text (used by the live server, every time a post is analyzed).
- **`.pkl` files** — the actual trained models, saved to disk (these are the _output_
  of the `train_*.py` scripts). `.pkl` means "pickle", Python's format for saving
  objects to a file.

### `models/_init_.py`

An empty file. Its job is to tell Python "treat this folder as a package" so that
`main.py` can do `from models import toxicity, clickbait, emotion, sentiment, fake_news`.

> ⚠️ **Naming detail worth knowing:** Python's real convention is `__init__.py`
> (two underscores on each side). This file is named `_init_.py` (one underscore on
> each side) instead. Because it's empty and modern Python (3.3+) can treat folders
> as "namespace packages" even without any `__init__.py` file at all, the imports in
> `main.py` still work fine. But if you ever add code _inside_ this file expecting it
> to run automatically, it won't — rename it to `__init__.py` to be safe.

### `models/bn_text_utils.py`

**Purpose:** One shared text-cleaning function, `normalize_bn_text()`, used by
every Bangla model — both at training time (`train_*_bn.py`) and at prediction time
(`toxicity.py`, `clickbait.py`, `emotion.py`). Keeping this logic in one file
guarantees training and live prediction always clean text exactly the same way.

**What it does to a piece of Bangla text, in order:**

1. Unicode-normalizes it (`NFC` form).
2. **Deletes zero-width characters** (ZWNJ/ZWJ). Turning them into spaces would cut words in
   half.
3. Removes HTML tags and URLs.
4. Turns Bangla digits into 0-9.
5. **Joins in-word junk characters** such as `’` or `;` that sit between two Bangla letters
   (`জে’লা` → `জেলা`, `কাঁ;টা` → `কাঁটা`). Some sites insert them to dodge filters.
6. Removes "N hours ago" and date/time stamps.
7. Removes punctuation, but keeps Bangla script characters and normal word characters.
8. Collapses 3+ repeated letters down to 2 (e.g. "ভালোওওওও" → "ভালোও") so stretched words
   don't create noise in the vocabulary.
9. Collapses multiple spaces into one, and trims the ends.

> **This function must stay identical to `clean_text()` in `prepare_all.py`.** If you change
> one, change the other and retrain the four Bangla models together (`DATA-PIPELINE.md` →
> "Train / serve parity"). The same file also holds `detect_lang()`, which decides between
> the `bn`, `banglish` and `en` paths.

### `models/toxicity.py`

**Purpose:** Detects toxic language in both English and Bangla.

**How it works:**

- Checks if the text is Bangla script (regex on the Bengali Unicode block). If yes,
  routes to the Bangla pipeline; if no, routes to the English pipeline.
- **English:** loads `unitary/toxic-bert` via `transformers.pipeline(...)` on first
  import. This can take 10–30 seconds the first time (it may also download the
  model from the internet if not cached). Runs on CPU (`device=-1`). Returns 6
  sub-scores (`toxic`, `severe_toxic`, `obscene`, `threat`, `insult`,
  `identity_hate`) plus a summary `toxicity_score`.
- **Bangla:** loads `toxicity_model_bn.pkl` + `toxicity_vectorizer_bn.pkl` (a
  word+char vectorizer pair). Normalizes text with `bn_text_utils`, vectorizes it,
  and gets a single hate/not-hate probability. Since this model is binary, only
  `toxic` and `toxicity_score` are filled in for Bangla — the other English-only
  sub-categories stay `0`.
- If either model fails to load, or the text is empty, `predict()` safely returns
  all zeros instead of crashing the whole server.

> ⚠️ **Path detail:** unlike `clickbait.py`, `emotion.py`, and `fake_news.py` (which
> all use `os.path.join(os.path.dirname(__file__), ...)` to build an absolute path
> to their `.pkl` files), `toxicity.py` loads its Bangla files using a hardcoded
> relative path: `joblib.load("models/toxicity_model_bn.pkl")`. This only works if
> the server is started from inside the `backend/` folder. If you ever run
> `main.py` from a different working directory, this is the one file that will
> break — worth fixing for consistency with the other three model files.

### `models/clickbait.py`

**Purpose:** Scores how "clickbait-y" a post is, in either language.

**How it works:**

- Checks the script of the text, same Bangla-detection regex as `toxicity.py`.
- **English:** loads `clickbait_model.pkl` + `clickbait_vectorizer.pkl` once, on
  import. `predict(text)` vectorizes the text and returns the model's probability
  that it's clickbait.
- **Bangla:** loads `clickbait_model_bn.pkl` + `clickbait_vectorizer_bn.pkl` (a
  `(word_vectorizer, char_vectorizer)` tuple). Normalizes the text with
  `bn_text_utils.normalize_bn_text()` first, builds word and char TF-IDF vectors,
  stacks them together, then predicts.
- If a model failed to load, or the text is empty, it safely returns
  `{"clickbait_score": 0.0}`.

### `models/emotion.py`

**Purpose:** Predicts the dominant emotion in a post, in either language.

**How it works:**

- Same Bangla-detection routing as the other two.
- **English:** loads `emotion_model.pkl`, `emotion_vectorizer.pkl`, and
  `emotion_labels.pkl` (the ordered list of the 6 emotion names).
- **Bangla:** loads `emotion_model_bn.pkl`, `emotion_vectorizer_bn.pkl` (word+char
  pair), and `emotion_labels_bn.pkl`. Uses the same normalize → word+char TF-IDF →
  stack pipeline as Bangla Clickbait.
- Either way, `predict(text)` returns a score per emotion, plus:
  - `dominant_emotion` — whichever emotion scored highest.
  - `negative_emotion_score` — the sum of `anger + fear + sadness` (used by
    `main.py` in the harmful-score formula).
- If nothing loaded, or the text is empty, it returns all-zero scores with
  `dominant_emotion: "neutral"`.

### `models/fake_news.py`

**Purpose:** Estimates how likely a post is to be fake/misleading news, in either
language.

**How it works:**

- Same Bangla-detection routing, but uses a slightly higher threshold (30% of
  letters must be Bangla script) than the other three models.
- Skips scoring entirely if the text is shorter than 15 words — returns
  `{"fake_news_score": 0.0, "note": "too_short_for_analysis"}`, since a short
  caption or meme isn't really a "news article" and TF-IDF has nothing meaningful
  to work with.
- Skips scoring if the text has fewer than 2 news-reporting cues (`পুলিশ`, `জানিয়েছেন`, `said`,
  ...), returning `0.0` with the note `not_news_like`. `FAKE_NEWS_MIN_CUES=0` switches
  this off.
- **Bangla text is cleaned with `normalize_bn_text()` before scoring**, because the Bangla
  vectorizer splits on whitespace and expects the same cleaned text it was trained on.
- **English:** loads `fake_news_model_en.pkl` + `fake_news_vectorizer_en.pkl`.
- **Bangla:** loads `fake_news_model_bn.pkl` + `fake_news_vectorizer_bn.pkl`.
- Label convention (both languages): `0 = fake`, `1 = real`. `fake_news_score` is
  defined as `P(label = 0)`, i.e. the probability the model assigns to "fake" — the
  code looks up `classes_.index(0)` to always grab the right column regardless of
  how scikit-learn orders the classes internally.
- If the winning model doesn't support `predict_proba` (shouldn't happen since
  training calibrates it, but handled defensively anyway), it falls back to a hard
  0.0/1.0 based on the plain prediction.
- Response includes a `lang` field (`"en"` or `"bn"`) so callers know which model
  answered.

### `models/sentiment.py`

**Purpose:** This is **not a machine learning model** — it's a simple calculation
based on the emotion scores that `emotion.py` already produced (in whichever
language that ran in). This saves time and avoids training a separate model, in
either language, for something the emotion model already tells us.

**How it works:**

- `positive = joy + love`
- `negative = sadness + anger + fear`
- `neutral = surprise`
- Whichever of the 3 groups is largest decides the `sentiment_label`
  ("positive" / "negative" / "neutral").
- `sentiment_score = positive - negative` (can be a negative number, meaning the post
  leans negative overall).

### `models/*.pkl` files

These are the saved, trained models themselves — not human-readable code. They are
loaded by `toxicity.py`, `clickbait.py`, `emotion.py`, and `fake_news.py` using
`joblib.load(...)`. If you retrain any model with its matching `train_*.py` script,
its `.pkl` files get overwritten with new versions. Remember: these are gitignored
(see the note at the top of this doc), so they need to be present locally even
though they won't show up in `git status` as untracked-but-expected.
