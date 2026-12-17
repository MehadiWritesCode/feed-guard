## 📄 License

[![License: AGPL v3](https://img.shields.io/badge/License-AGPLv3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

Copyright © 2026 **Md. Mehadi Hasan**. Created by **Md. Mehadi Hasan**.

FeedGuard is licensed under the [GNU Affero General Public License v3.0](./LICENSE) (AGPL-3.0-only), with additional attribution and naming terms under Section 7 of the AGPL-3.0. See the [NOTICE.md](./NOTICE.md) file for details.

# 🛡️ FeedGuard

**An AI-powered Chrome extension that protects your mental health on Facebook.**

FeedGuard watches your Facebook feed in real time. It checks each post for clickbait, toxic language, fake news, and negative emotion. If a post looks harmful, it shows a warning badge right on the post. Every week, you get a report of what you have seen.

FeedGuard works in **English and Bangla**, with partial support for **Banglish** (romanized Bangla, e.g. `tumi onek valo`).

> University ML course project + portfolio piece.
>
> **Be realistic:** the models were tested on public datasets, never on a labelled Facebook feed, so real accuracy is unknown and likely lower. FeedGuard reads **text only** (no images, video or Reels). Read the honest limits in [`Z_DOCS/analysis/limitation.md`](./Z_DOCS/analysis/limitation.md) and the real numbers in [`Z_DOCS/analysis/output.md`](./Z_DOCS/analysis/output.md).

---

## 📸 Screenshots

**Login**

![Login screen with Sign in with Google](./assets/login-page.png)

**Dashboard**

![Dashboard overview with weekly stats](./assets/dashboard.png)

**Extension loaded in Chrome**

![FeedGuard extension in chrome://extensions](./assets/extensions.png)

**Extension running on Facebook**

![FeedGuard panel and status badge on the Facebook feed](./assets/live-output.png)

**FeedGuard shows a warning on the post**

![FeedGuard warning banner with the reason, shown on a Facebook post](./assets/live-output2.png)

**Live analysis panel (per-post signals)**

![Panel listing each post with toxicity, clickbait, emotion and fake news scores](./assets/sidebar.png)

**Posts being analyzed live (browser console)**

![Content script scanning and analyzing posts in the DevTools console](./assets/browser-console-analyze.png)

**Backend analyzing posts (terminal)**

![Backend terminal logging each analyzed post with its scores](./assets/terminal-output.png)

**Dashboard sessions list (Recent Sessions)**

![Dashboard recent sessions list](./assets/after-analyze.png)

---

## What It Does

- 🔍 Scans posts and comments as you scroll Facebook
- ⚠️ Flags harmful content (clickbait, toxicity, fake news) with a warning badge and a **reason**, right inside the feed
- 🌐 Works in **English and Bangla**, and partly in **Banglish**. The backend detects the language path of each text and picks the right model automatically
- 📊 Weekly dashboard: posts analyzed, harmful content count, screen time, mood trend
- 🔐 Sign in with Google — your data stays tied to your account, not a random anonymous ID

---

## How FeedGuard Decides If a Post Is Harmful

Every text is checked by **5 signals**:

| Signal    | What it checks                                                                              |
| --------- | ------------------------------------------------------------------------------------------- |
| Toxicity  | Hateful, insulting, or threatening language                                                 |
| Clickbait | A sensational headline made to trick you into clicking                                      |
| Emotion   | The main feeling in the post (joy, sadness, anger, fear, love, surprise)                    |
| Sentiment | Overall positive, negative, or neutral tone (calculated from Emotion, not a separate model) |
| Fake News | How much the writing _resembles_ misleading news (a style estimate, **not a fact-check**)   |

| Signal    | English              | Bangla (script) | Banglish (romanized)         |
| --------- | -------------------- | --------------- | ---------------------------- |
| Toxicity  | `unitary/toxic-bert` | self-trained    | self-trained (+ toxic types) |
| Clickbait | self-trained         | self-trained    | not supported                |
| Emotion   | self-trained         | self-trained    | self-trained                 |
| Fake News | self-trained         | self-trained    | not supported                |

**When is something flagged?** When toxicity (≥ 0.70), clickbait (≥ 0.80) or fake news
(≥ 0.80) reaches its own threshold, or (for posts, not Banglish) when the weighted blend of all signals reaches 0.65.
Strong negative emotion alone never flags a post. Every flag shows its reason. Rules:
`backend/scoring.py`; explanation: [`Z_DOCS/backend/ML-MODELS.md`](./Z_DOCS/backend/ML-MODELS.md).

### Model results

Held-out test sets, de-duplicated and leak-free (threshold 0.50):

| Model                      | Algorithm           | Accuracy | Key metric                            |
| -------------------------- | ------------------- | -------: | ------------------------------------- |
| English fake news          | ANN (MLP)           |    93.3% | macro-F1 0.93                         |
| Bangla fake news           | ANN (MLP)           |    96.0% | fake-class F1 0.86                    |
| English clickbait          | Logistic Regression |      95% | macro-F1 0.95                         |
| Bangla clickbait           | Random Forest       |    82.8% | macro-F1 0.79 (unseen websites)       |
| Bangla emotion (6 class)   | Logistic Regression |    62.9% | macro-F1 0.52                         |
| Bangla hate speech         | Logistic Regression |    90.4% | macro-F1 0.89                         |
| Banglish toxicity          | Logistic Regression |    93.5% | macro-F1 0.93 (test set is 50% toxic) |
| Banglish emotion (6 class) | Logistic Regression |    59.3% | macro-F1 0.59                         |
| English emotion (6 class)  | Logistic Regression |      89% | —                                     |

The app flags only at stricter thresholds than 0.50, so it flags fewer items and misses more (for example Bangla clickbait recall is about 31% at the deployed 0.80). English toxicity (`toxic-bert`) was not evaluated in this project. These are **public datasets, not real Facebook feeds**; real accuracy is lower. Table with deployed-threshold numbers: [`Z_DOCS/analysis/output.md`](./Z_DOCS/analysis/output.md). Graphs
(confusion matrices, ROC and precision-recall curves, threshold analysis) for every model:
[`Z_DOCS/figures/02_models/`](./Z_DOCS/figures/02_models) — see
[`Z_DOCS/EVALUATION-REPORTS.md`](./Z_DOCS/EVALUATION-REPORTS.md).

---

## Tech Stack

| Part              | Tech                                                                 |
| ----------------- | -------------------------------------------------------------------- |
| Browser Extension | JavaScript (Manifest V3)                                             |
| Backend API       | Python + FastAPI                                                     |
| ML Models         | scikit-learn (self-trained), HuggingFace Transformers (`toxic-bert`) |
| Database + Auth   | Supabase (Postgres + Google OAuth)                                   |
| Dashboard         | Next.js 16 + TypeScript + Tailwind + Recharts                        |

---

## Project Structure

```
feed-guard/
├── backend/        → FastAPI server, ML models, training + data-cleaning + report scripts
│   ├── scoring.py          what gets flagged, and why
│   ├── prepare_all.py      cleans all datasets → data/clean/
│   ├── train_*.py          one script per model
│   └── models/             prediction code + trained .pkl files
├── extensions/     → Chrome extension (content script, popup, background)
├── frontend/       → Next.js dashboard
├── supabase/       → Supabase CLI link info (the table SQL is in Z_DOCS/SETUP-GUIDE.md)
├── scripts/        → generate_reports.py (graphs + metrics), organize_figures.py
├── assets/         → README screenshots
└── Z_DOCS/         → all documentation + figures/ (evaluation graphs)
```

---

## Running It Locally

First-time setup (Supabase tables, Google login, `.env` files, `npm install`, `pip install`) is in [`Z_DOCS/SETUP-GUIDE.md`](./Z_DOCS/SETUP-GUIDE.md).

**1. Backend**

```powershell
cd backend
venv\Scripts\Activate.ps1
python main.py            # or: python -m uvicorn main:app
```

Runs at `http://localhost:8000`

**2. Frontend**

```powershell
cd frontend
npm run dev
```

Runs at `http://localhost:3000`

**3. Extension**

```
chrome://extensions/ → Enable Developer Mode → Load unpacked → select /extensions folder
```

> ⚠️ Backend must be running _before_ you use the extension on Facebook, or requests will fail.
>
> 🔒 Create your own `.env` files (see [`Z_DOCS/SETUP-GUIDE.md`](./Z_DOCS/SETUP-GUIDE.md), Part A and B). **Never commit them**: they hold your database keys.

---

## Training the Models Yourself

The trained `.pkl` files are not in git. To rebuild them (from `backend/`):

```powershell
pip install matplotlib openpyxl
python prepare_all.py --data-dir data --out-dir data/clean    # clean every dataset
python train_fake_news_en.py                                   # then the other train_*.py scripts
python ../scripts/generate_reports.py                           # graphs + metrics
```

Full step-by-step guide: [`Z_DOCS/backend/TRAINING-GUIDE.md`](./Z_DOCS/backend/TRAINING-GUIDE.md). What was wrong with the raw data and how it was fixed: [`Z_DOCS/backend/DATA-PIPELINE.md`](./Z_DOCS/backend/DATA-PIPELINE.md).

---

## Current Status

| Feature                                        | Status                                                               |
| ---------------------------------------------- | -------------------------------------------------------------------- |
| Google Sign-In                                 | ✅ Working                                                           |
| Extension detects & sends posts and comments   | ✅ Working                                                           |
| Session tracking & dashboard                   | ✅ Working (the "What's In Your Feed" bars currently always show 0%) |
| Toxicity detection (English, Bangla, Banglish) | ✅ Working                                                           |
| Clickbait detection (English, Bangla)          | ✅ Working                                                           |
| Emotion detection (English, Bangla, Banglish)  | ✅ Working (Bangla `fear`/`surprise` weak)                           |
| Fake news style estimate (English, Bangla)     | ✅ Working (news-like text only)                                     |
| Data cleaning pipeline + evaluation graphs     | ✅ Done                                                              |
| Banglish clickbait / fake news                 | ❌ Not supported                                                     |
| Images, video, Reels                           | ❌ Not accessed or analyzed (text only)                              |
| Backend authentication                         | ❌ Missing (do not deploy publicly as is)                            |
| Settings / detox mode / mood entry screen      | ❌ Not wired up                                                      |
| Scam detection                                 | 🕒 Planned (no code in this repo yet)                                |
| Political bias / echo chamber                  | 🕒 Planned (score is always 0)                                       |

### Known limitations

- Models are trained on public datasets; real Facebook posts are longer, mixed-language and full of memes, so expect more mistakes there.
- Fake news is a writing-style estimate and cannot verify facts.
- Bangla clickbait labels mean "sensational style", and the Bangla hate model over-scores the word `বাচ্চা`.
- The extension reads page text only. A post whose message is only inside an image is skipped, and video/Reels are not checked.
- It depends on Facebook's current page layout and can stop finding posts when Facebook changes it.
- Thresholds are hand-picked and were never validated on real posts.

Full honest list: [`Z_DOCS/analysis/limitation.md`](./Z_DOCS/analysis/limitation.md). Real numbers: [`Z_DOCS/analysis/output.md`](./Z_DOCS/analysis/output.md).

---

## Documentation

This README is the quick-start. For deeper detail on any part of the project — database schema, API endpoints, ML model choices, data cleaning, training, evaluation graphs, extension and frontend internals, setup steps, and debugging notes — see the **[`/Z_DOCS`](./Z_DOCS)** folder (start at [`Z_DOCS/README.md`](./Z_DOCS/README.md)).

| Doc                                         | Covers                                                                           |
| ------------------------------------------- | -------------------------------------------------------------------------------- |
| `Z_DOCS/PROJECT-OVERVIEW.md`                | Big picture, how all 3 parts talk to each other, data flow                       |
| `Z_DOCS/SETUP-GUIDE.md`                     | Run everything manually: Supabase SQL, backend, dashboard, extension, retraining |
| `Z_DOCS/analysis/limitation.md`             | Honest limitations, security gaps, unfinished features, known bugs               |
| `Z_DOCS/analysis/output.md`                 | Real model numbers, deployed thresholds, API output, what the user sees          |
| `Z_DOCS/database/DATABASE-SCHEMA.md`        | Supabase tables and columns                                                      |
| `Z_DOCS/backend/BACKEND-API.md`             | All backend endpoints, request/response shapes                                   |
| `Z_DOCS/backend/BACKEND-FILES-EXPLAINED.md` | Every backend file explained                                                     |
| `Z_DOCS/backend/ML-MODELS.md`               | Models, results, how signals become a flag                                       |
| `Z_DOCS/backend/DATA-PIPELINE.md`           | Dataset cleaning, problems found in raw data, label conventions                  |
| `Z_DOCS/backend/TRAINING-GUIDE.md`          | Retrain every model, step by step                                                |
| `Z_DOCS/backend/CHANGELOG.md`               | What changed and when                                                            |
| `Z_DOCS/EVALUATION-REPORTS.md`              | The graphs in `Z_DOCS/figures/` and how to read them                             |
| `Z_DOCS/extensions/EXTENSION-EXPLAINED.md`  | Every extension file — how it talks to the backend                               |
| `Z_DOCS/frontend/FRONTEND-EXPLAINED.md`     | Every frontend file — pages, components, API bridge                              |
| `Z_DOCS/TROUBLESHOOTING.md`                 | Common errors and how to fix them                                                |

---

## Notes

- This is a solo student project — no paid APIs, no GPU. All models run on CPU with free/open-source tools.
- English and Bangla are supported; Banglish is supported for toxicity and emotion. The backend detects the language path of the text and picks the right model on its own.
- The post text is analysed live and is **not stored** in the database; only scores, the emotion label and the flag are saved.
- Scam detection is only a plan; see the "Current Status" table above.

---

**Made by MD. Mehadi Hasan**
📧 mehadi.hasan.engr@gmail.com

## Datasets & Credits

The Banglish datasets below are the only ones with a formal citation requirement (CC BY 4.0). The other training datasets are listed in the next sub-section.

### Banglish emotion model

The Banglish emotion classifier is trained on:

Faisal, M. R., Shifa, A. M., Rahman, M. H., Uddin, M. A., & Rahman, R. M. (2024).
_Bengali & Banglish: A Monolingual Dataset for Emotion Detection in Linguistically
Diverse Contexts_ (Version 2) [Data set]. Mendeley Data.
https://doi.org/10.17632/4dnrwbxt8n.2

Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

**Changes made:** used only the Banglish text column and the emotion label; lowercased
and normalised the text; removed duplicate rows; split into train/held-out sets;
trained a TF-IDF (word + character n-gram) + Logistic Regression classifier. The
dataset itself is not redistributed in this repository.

The dataset was compiled by its authors from EmoNoBa, UBMEC, MONOVAB and
YouTube/Twitter comments; see the original paper for those sources.

### Banglish toxicity model

Trained on: Nuha, M. B. R., Anjum, S., & Ullah, M. A. (2025).
_Code-mixed Chaos: Multi-labeled Banglish & Bangla Corpus for Toxicity analysis_
(Version 1) [Data set]. Mendeley Data. https://doi.org/10.17632/23dp3t88vk.1
Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
Changes made: used only Banglish.xlsx; lowercased/normalised text; removed duplicates;
trained a TF-IDF (word + character n-gram) + Logistic Regression classifier. The dataset
is not redistributed in this repository.

### Other datasets used for training

| Model                                             | Dataset                                                                                                                                                                                                               |
| ------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| English fake news                                 | WELFake, https://zenodo.org/record/4561253                                                                                                                                                                            |
| English clickbait                                 | Kaggle _Clickbait Dataset_, https://www.kaggle.com/datasets/amananandrai/clickbait-dataset                                                                                                                            |
| English emotion                                   | `dair-ai/emotion`, https://huggingface.co/datasets/dair-ai/emotion                                                                                                                                                    |
| English toxicity                                  | pretrained `unitary/toxic-bert` (no training data used here)                                                                                                                                                          |
| Bangla fake news, clickbait, emotion, hate speech | public Bangla datasets (BanFakeNews-style, BanglaBait-style, EmoNoBa-style, a Bangla hate-speech comment set); see the header of each `backend/train_*.py` and [`Z_DOCS/DATA-PIPELINE.md`](./Z_DOCS/DATA-PIPELINE.md) |

None of the datasets is redistributed in this repository. Check each dataset's own licence
before you publish or reuse trained models or cleaned copies.
