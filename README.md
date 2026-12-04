## 📄 License

[![License: AGPL v3](https://img.shields.io/badge/License-AGPLv3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

Copyright © 2026 **Md. Mehadi Hasan**.

FeedGuard is licensed under the [GNU Affero General Public License v3.0](./LICENSE) (AGPL-3.0-only), with additional attribution and naming terms under Section 7 of the AGPL-3.0. See the [NOTICE.md](./NOTICE.md) file for details.

Created by **Md. Mehadi Hasan**.

Copyright © 2026 **Md. Mehadi Hasan**.

This project is licensed under the [GNU General Public License v3.0](./LICENSE).

# 🛡️ FeedGuard

**An AI-powered Chrome extension that protects your mental health on Facebook.**

FeedGuard watches your Facebook feed in real time. It checks each post for clickbait, toxic language, fake news, and negative emotion. If a post looks harmful, it shows a warning badge right on the post. Every week, you get a report of what you have seen.

FeedGuard works in **both English and Bangla**.

> University ML course project + portfolio piece.

---

## 📸 Screenshots

### 1. Setup

**Login**

![Login screen](./assets/login-page.png)

**Extension loaded in Chrome**

![FeedGuard extension in chrome://extensions](./assets/extensions.png)

**Backend analyzing posts (terminal)**

![Backend terminal logging analyzed posts](./assets/terminal-output.png)

### 2. Live on Facebook

**Extension analyzing posts in real time**

![FeedGuard panel showing analyzed posts on Facebook](./assets/live-output.png)

**Warning shown on a flagged post**

![FeedGuard warning banner on a flagged post with the extension popup open](./assets/live-output2.png)

**Per-post scores in the sidebar panel**

![Sidebar panel showing toxicity, clickbait and emotion scores](./assets/sidebar.png)

**Content script logs (browser console)**

![Content script logs in DevTools console](./assets/browser-console-analyze.png)

### 3. Dashboard

**Weekly overview**

![Dashboard overview](./assets/dashboard.png)

**Recent sessions after browsing**

![Dashboard recent sessions after browsing](./assets/after-analyze.png)

---

## What It Does

- 🔍 Scans posts as you scroll Facebook
- ⚠️ Flags harmful content (clickbait, toxicity, fake news, negative emotion) with a warning badge, right inside the feed
- 🌐 Works in **English and Bangla** — the backend detects the language of each post and picks the right model automatically
- 📊 Weekly dashboard: posts analyzed, harmful content count, screen time, mood trend
- 🔐 Sign in with Google — your data stays tied to your account, not a random anonymous ID

---

## How FeedGuard Decides If a Post Is Harmful

Every post is checked by **5 signals**:

| Signal    | What it checks                                                                              |
| --------- | ------------------------------------------------------------------------------------------- |
| Toxicity  | Hateful, insulting, or threatening language                                                 |
| Clickbait | A sensational headline made to trick you into clicking                                      |
| Emotion   | The main feeling in the post (joy, sadness, anger, fear, love, surprise)                    |
| Sentiment | Overall positive, negative, or neutral tone (calculated from Emotion, not a separate model) |
| Fake News | How likely the post is to be false or misleading information                                |

Each of these has its own model for English and its own model for Bangla, except Sentiment, which is just math on top of the Emotion result. See [`Z_DOCS/ML-MODELS.md`](./Z_DOCS/ML-MODELS.md) for the full detail on every model.

---

## Tech Stack

| Part              | Tech                                          |
| ----------------- | --------------------------------------------- |
| Browser Extension | JavaScript (Manifest V3)                      |
| Backend API       | Python + FastAPI                              |
| ML Models         | HuggingFace Transformers, scikit-learn        |
| Database + Auth   | Supabase (Postgres + Google OAuth)            |
| Dashboard         | Next.js 16 + TypeScript + Tailwind + Recharts |

---

## Project Structure

```
feed-guard-1.0.0/
├── backend/        → FastAPI server + ML models (English + Bangla)
├── extensions/      → Chrome extension (content script, popup, background)
└── frontend/        → Next.js dashboard
```

---

## Running It Locally

**1. Backend**

```powershell
cd backend
venv\Scripts\Activate.ps1
python main.py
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

---

## Current Status

| Feature                                | Status                                    |
| -------------------------------------- | ----------------------------------------- |
| Google Sign-In                         | ✅ Working                                |
| Extension detects & sends posts        | ✅ Working                                |
| Session tracking & dashboard           | ✅ Working                                |
| Toxicity detection (English + Bangla)  | ✅ Working                                |
| Clickbait detection (English + Bangla) | ✅ Working                                |
| Emotion detection (English + Bangla)   | ✅ Working                                |
| Fake news detection (English + Bangla) | ✅ Working                                |
| Scam detection                         | 🚧 In progress (training in Google Colab) |
| Political bias / echo chamber          | 🕒 Planned                                |

---

## Documentation

This README is the quick-start. For deeper detail on any part of the project — database schema, API endpoints, ML model choices, extension internals, frontend internals, setup steps, and debugging notes — see the **[`/Z_DOCS`](./Z_DOCS)** folder.

| Doc                                 | Covers                                                                           |
| ----------------------------------- | -------------------------------------------------------------------------------- |
| `Z_DOCS/PROJECT-OVERVIEW.md`        | Big picture, how all 3 parts talk to each other, data flow                       |
| `Z_DOCS/DATABASE-SCHEMA.md`         | Full Supabase schema — every table, every column                                 |
| `Z_DOCS/BACKEND-API.md`             | All backend endpoints, request/response shapes                                   |
| `Z_DOCS/BACKEND-FILES-EXPLAINED.md` | Every backend file explained (config, models, training scripts)                  |
| `Z_DOCS/ML-MODELS.md`               | ML model choices, accuracy, English + Bangla, what's built vs. still in progress |
| `Z_DOCS/EXTENSION-EXPLAINED.md`     | Every extension file — how it talks to the backend                               |
| `Z_DOCS/FRONTEND-EXPLAINED.md`      | Every frontend file — pages, components, API bridge                              |
| `Z_DOCS/SETUP-GUIDE.md`             | Step-by-step: run the whole project locally, train every model                   |
| `Z_DOCS/TROUBLESHOOTING.md`         | Common errors hit during development, and how to fix them                        |

---

## Notes

- This is a solo student project — no paid APIs, no GPU. All models run on CPU with free/open-source tools.
- Both English and Bangla posts are supported. The backend checks the script of the text and picks the right model on its own.
- Scam detection is being trained as a 5th self-trained signal — see the "Current Status" table above.

---

**Made by MD. Mehadi Hasan**
📧 mehadi.hasan.engr@gmail.com

## Datasets & Credits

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
