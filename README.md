## 📄 License

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

Copyright © 2026 **Md. Mehadi Hasan**.

This project is licensed under the [GNU General Public License v3.0](./LICENSE).

# 🛡️ FeedGuard

**AI-powered Chrome extension that protects your mental health on Facebook.**

FeedGuard watches your Facebook feed in real time and flags clickbait, toxic, and emotionally manipulative content — then shows you a weekly report of what you've been exposed to.

> University ML course project + portfolio piece.

---

## 📸 Screenshots

**Login**

![Login screen](./assets/login-page.png)

**Dashboard**

![Dashboard overview](./assets/dashboard.png)

**Extension loaded in Chrome**

![FeedGuard extension in chrome://extensions](./assets/extensions.png)

**Extension scanning Facebook posts (browser console)**

![Content script scanning posts in DevTools console](./assets/console.png)

**A post being analyzed live (browser console)**

![Post analysis log in DevTools console](./assets/console-analyze.png)

**Backend server starting up (terminal)**

![Backend terminal loading models and starting Uvicorn](./assets/terminal-output.png)

**Backend analyzing posts (terminal)**

![Backend terminal logging analyzed posts](./assets/terminal-analyze.png)

**Dashboard after a session (Recent Sessions)**

![Dashboard recent sessions after browsing](./assets/after-analyze.png)

---

## What It Does

- 🔍 Scans posts as you scroll Facebook
- ⚠️ Flags harmful content (clickbait, toxicity, manipulation) with an in-feed warning badge
- 📊 Weekly dashboard: posts analyzed, harmful content count, screen time, mood trend
- 🔐 Sign in with Google — your data stays tied to your account, not a random anonymous ID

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
feed-guard-2.0/
├── backend/        → FastAPI server + ML models
├── extensions/       → Chrome extension (content script, popup, background)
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

| Feature                         | Status         |
| ------------------------------- | -------------- |
| Google Sign-In                  | ✅ Working     |
| Extension detects & sends posts | ✅ Working     |
| Session tracking & dashboard    | ✅ Working     |
| Toxicity detection (real ML)    | ✅ Working     |
| Clickbait detection (real ML)   | 🚧 In progress |
| Emotion detection (real ML)     | 🚧 In progress |
| Political bias / echo chamber   | 🕒 Planned     |

---

## Documentation

This README is the quick-start. For deeper detail on any part of the project — database schema, API endpoints, ML model choices, extension internals, frontend internals, setup steps, and debugging notes — see the **[`/Z_DOCS`](./Z_DOCS)** folder.

| Doc                                 | Covers                                                          |
| ----------------------------------- | --------------------------------------------------------------- |
| `Z_DOCS/README.md`                  | Index — where to start reading                                  |
| `Z_DOCS/PROJECT-OVERVIEW.md`        | Big picture, how all 3 parts talk to each other, data flow      |
| `Z_DOCS/DATABASE-SCHEMA.md`         | Full Supabase schema — every table, every column                |
| `Z_DOCS/BACKEND-API.md`             | All backend endpoints, request/response shapes                  |
| `Z_DOCS/BACKEND-FILES-EXPLAINED.md` | Every backend file explained (config, models, training scripts) |
| `Z_DOCS/ML-MODELS.md`               | ML model choices, accuracy, what's built vs. still placeholder  |
| `Z_DOCS/EXTENSION-EXPLAINED.md`     | Every extension file — how it talks to the backend              |
| `Z_DOCS/FRONTEND-EXPLAINED.md`      | Every frontend file — pages, components, API bridge             |
| `Z_DOCS/SETUP-GUIDE.md`             | Step-by-step: run the whole project locally                     |
| `Z_DOCS/TROUBLESHOOTING.md`         | Common errors hit during development, and how to fix them       |

---

## Notes

- This is a solo student project — no paid APIs, no GPU. All ML runs on CPU with free/open-source models.
- Currently English-only; Bangla text in posts is a known limitation.

---

**Made by MD. Mehadi Hasan**
📧 mehadi.hasan.engr@gmail.com
