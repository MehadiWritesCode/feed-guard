# 04 — Backend Files Explained

This doc walks through **every file** inside `/backend`, one by one, in simple English.

```
backend/
├── config.py
├── database.py
├── main.py
├── requirements.txt
├── train_clickbait.py
├── train_emotion.py
├── data/
│   └── clickbait_data.csv
└── models/
    ├── _init_.py
    ├── clickbait.py
    ├── clickbait_model.pkl
    ├── clickbait_vectorizer.pkl
    ├── emotion.py
    ├── emotion_model.pkl
    ├── emotion_vectorizer.pkl
    ├── emotion_labels.pkl
    ├── sentiment.py
    └── toxicity.py
```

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
will run — see `08-SETUP-GUIDE.md`.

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
every API endpoint (see `03-BACKEND-API.md` for the full list of endpoints and what
each one does).

**High-level structure of this file:**
1. Imports FastAPI, Supabase, and the 4 model files (`toxicity`, `clickbait`,
   `emotion`, `sentiment`).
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

| Package         | What it's for                                             |
| ---------------- | -------------------------------------------------------------- |
| `fastapi`        | The web framework that defines the API endpoints                 |
| `uvicorn`        | The server that actually runs FastAPI and listens for requests    |
| `pydantic`       | Used by FastAPI to validate request/response data                  |
| `python-dotenv`  | Loads the `.env` file into environment variables                    |
| `supabase`       | The Python client library to talk to the Supabase database           |
| `transformers`   | HuggingFace library — used to load the pretrained toxicity model      |
| `torch`          | PyTorch — the deep learning engine the toxicity model runs on         |
| `scikit-learn`   | Used to build and run the clickbait and emotion models (Logistic Regression) |
| `joblib`         | Used to save/load the trained `.pkl` model files                       |
| `pandas`         | Used to read the clickbait training CSV file                            |
| `datasets`       | HuggingFace library — used to download the emotion training dataset       |
| `PyJWT`          | For decoding JSON Web Tokens (imported but not actively used for auth checks in the current code) |

---

## `train_clickbait.py`

**Purpose:** A **one-time script** you run yourself to train the clickbait model from
scratch. It is not run automatically by the server — you run it manually with:
```
python train_clickbait.py
```

**What it does, step by step:**
1. Looks for `data/clickbait_data.csv`. If it's missing, it stops and tells you where
   to download it (Kaggle's Clickbait Dataset).
2. Loads the CSV into a table using `pandas`.
3. Splits the data: 80% for training, 20% for testing (to check accuracy afterward).
4. Converts headline text into numbers using `TfidfVectorizer` — a method that turns
   words into a list of numbers based on how important/unusual each word is.
5. Trains a `LogisticRegression` model — a simple, explainable machine learning
   algorithm — to learn the difference between clickbait and normal headlines.
6. Prints an accuracy report (precision, recall, etc.).
7. Saves 2 files: `models/clickbait_model.pkl` (the trained model) and
   `models/clickbait_vectorizer.pkl` (the tool that converts new text into numbers
   the same way the model was trained on).

---

## `train_emotion.py`

**Purpose:** Same idea as above, but for the emotion model. Also a manual, one-time
script.

**What it does, step by step:**
1. Downloads the `dair-ai/emotion` dataset directly from HuggingFace (needs internet
   the first time you run it).
2. The dataset has 6 emotion labels: `sadness`, `joy`, `love`, `anger`, `fear`,
   `surprise`.
3. Converts the tweet text into numbers with `TfidfVectorizer` (same method as
   clickbait).
4. Trains a `LogisticRegression` model on the labeled tweets.
5. Prints a classification report showing accuracy per emotion.
6. Saves 3 files: `models/emotion_model.pkl`, `models/emotion_vectorizer.pkl`, and
   `models/emotion_labels.pkl` (the list of the 6 emotion names, in the correct order
   the model expects).

---

## `data/clickbait_data.csv`

**Purpose:** The raw training data for the clickbait model — about 32,000 headlines,
each labeled `1` (clickbait) or `0` (not clickbait). Downloaded from Kaggle. This
file is only used by `train_clickbait.py`, never by the live server.

---

## `models/` folder

This folder has two kinds of files:
- **`.py` files** — the code that *loads* a trained model and uses it to make
  predictions on new text (used by the live server, every time a post is analyzed).
- **`.pkl` files** — the actual trained models, saved to disk (these are the *output*
  of the `train_*.py` scripts). `.pkl` means "pickle", Python's format for saving
  objects to a file.

### `models/_init_.py`

An empty file. Its job is to tell Python "treat this folder as a package" so that
`main.py` can do `from models import toxicity, clickbait, emotion, sentiment`.

> ⚠️ **Naming detail worth knowing:** Python's real convention is `__init__.py`
> (two underscores on each side). This file is named `_init_.py` (one underscore on
> each side) instead. Because it's empty and modern Python (3.3+) can treat folders
> as "namespace packages" even without any `__init__.py` file at all, the imports in
> `main.py` still work fine. But if you ever add code *inside* this file expecting it
> to run automatically, it won't — rename it to `__init__.py` to be safe.

### `models/toxicity.py`

**Purpose:** Loads the pretrained `unitary/toxic-bert` model from HuggingFace and
uses it to score toxicity.

**How it works:**
- On first import, it tries to load the model using `transformers.pipeline(...)`.
  This can take 10–30 seconds the first time (it may also download the model files
  from the internet if they aren't cached locally yet).
- `device=-1` tells it to run on the CPU (no GPU needed).
- The `predict(text)` function runs the text through the model and returns scores
  for 6 categories: `toxic`, `severe_toxic`, `obscene`, `threat`, `insult`,
  `identity_hate`, plus a summary `toxicity_score` (same as `toxic`).
- If the model fails to load (e.g. no internet on first run), `predict()` safely
  returns all zeros instead of crashing the whole server.

### `models/clickbait.py`

**Purpose:** Loads the self-trained clickbait model (`clickbait_model.pkl` +
`clickbait_vectorizer.pkl`) and uses it to score how "clickbait-y" a post is.

**How it works:**
- Loads both `.pkl` files once, when the file is first imported.
- The `predict(text)` function: converts the text to numbers using the vectorizer,
  then asks the model for the probability the text is clickbait (a number from 0 to
  1), and returns `{"clickbait_score": ...}`.
- If the model failed to load, or the text is empty, it safely returns
  `{"clickbait_score": 0.0}`.

### `models/emotion.py`

**Purpose:** Loads the self-trained emotion model and predicts the dominant emotion
in a post.

**How it works:**
- Loads the model, the vectorizer, and the list of 6 label names.
- The `predict(text)` function returns a score (0 to 1) for each of the 6 emotions,
  plus:
  - `dominant_emotion` — whichever emotion scored highest.
  - `negative_emotion_score` — the sum of `anger + fear + sadness` (used later by
    `main.py` to help decide if a post is harmful).
- If the model isn't loaded or the text is empty, it returns all-zero scores with
  `dominant_emotion: "neutral"`.

### `models/sentiment.py`

**Purpose:** This is **not a machine learning model** — it's a simple calculation
based on the emotion scores that `emotion.py` already produced. This saves time and
avoids training a separate model for something the emotion model already tells us.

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
loaded by `clickbait.py` and `emotion.py` using `joblib.load(...)`. If you retrain
the models with `train_clickbait.py` or `train_emotion.py`, these files get
overwritten with new versions.
