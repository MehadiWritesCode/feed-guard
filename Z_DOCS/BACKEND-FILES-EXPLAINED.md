# 04 — Backend Files Explained

This doc walks through **every file** inside `/backend`, one by one, in simple English.

```
backend/
├── config.py
├── database.py
├── main.py
├── requirements.txt
├── train_clickbait.py
├── train_clickbait_bn.py
├── train_emotion.py
├── train_emotion_bn.py
├── train_fake_news_en.py
├── train_fake_news_bn.py
├── train_toxicity_bn.py
├── data/                          (gitignored — not in a fresh clone/zip)
└── models/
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
    └── toxicity_model_name_bn.pkl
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

These are all **one-time, manual scripts** — you run each one yourself with
`python train_xxx.py` to (re)build a model. None of them run automatically when the
server starts. Every one of them saves its output straight into `backend/models/`.

| Script                  | Builds                  | Input data expected at                    |
| ----------------------- | ----------------------- | ----------------------------------------- |
| `train_clickbait.py`    | English clickbait model | `data/clickbait_data.csv` (Kaggle)        |
| `train_clickbait_bn.py` | Bangla clickbait model  | `data/` (BanglaBait-style dataset)        |
| `train_emotion.py`      | English emotion model   | downloads `dair-ai/emotion` automatically |
| `train_emotion_bn.py`   | Bangla emotion model    | `data/` (EmoNoBa-style dataset)           |
| `train_fake_news_en.py` | English fake news model | `data/english/WELFake_Dataset.csv`        |
| `train_fake_news_bn.py` | Bangla fake news model  | `data/` (Bangla fake news dataset)        |
| `train_toxicity_bn.py`  | Bangla toxicity model   | `data/bengali_hate_speech.csv` (Kaggle)   |

Each script stops with a clear error message telling you exactly what file to
download and where to put it, if the expected input file is missing.

**`train_clickbait.py` / `train_emotion.py` (English, single-model):** train one
`TfidfVectorizer` + `LogisticRegression` pair directly, print an accuracy report,
and save `_model.pkl` / `_vectorizer.pkl` (+ `_labels.pkl` for emotion).

**`train_clickbait_bn.py` / `train_emotion_bn.py` / `train_toxicity_bn.py` (Bangla):**
all three share the same pattern:

1. Load and normalize text with `models/bn_text_utils.py` (so training and live
   prediction use identical preprocessing — no train/serve skew).
2. Build **two** TF-IDF vectorizers — one word-level, one character-level — and
   combine them with `hstack`. Character-level n-grams help catch misspellings and
   informal writing that word-level TF-IDF alone would miss.
3. Compare several classical models on this combined feature set.
4. Save the winning model, save the `(word_vectorizer, char_vectorizer)` tuple
   together as one `.pkl`, and save the winning model's name to its own small
   `_model_name_bn.pkl` file (just a string, for the record).

**`train_fake_news_en.py` / `train_fake_news_bn.py`:** the most thorough scripts —
they train and compare **7 different models** (Logistic Regression, KNN, Naive
Bayes, Decision Tree, SVM, ANN/MLP, Random Forest) on the same TF-IDF features, pick
whichever scored best on the test set, calibrate it with
`CalibratedClassifierCV` if it doesn't natively support `predict_proba` (e.g.
`LinearSVC`), and save the winner. The Bangla version also saves a
`fake_news_threshold_bn.pkl` (a decision threshold picked during training) — note
that `models/fake_news.py` currently does **not** load or use this threshold file;
it's saved for reference/future use but not wired in yet.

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
2. Removes URLs.
3. Removes punctuation, but keeps Bangla script characters and normal word
   characters.
4. Collapses 3+ repeated letters down to 2 (e.g. "ভালোওওওও" → "ভালোও") — informal
   writing often stretches letters for emphasis, and this keeps that from creating
   noise in the TF-IDF vocabulary.
5. Collapses multiple spaces into one, and trims the ends.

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
