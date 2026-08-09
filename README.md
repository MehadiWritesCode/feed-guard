## 📄 License

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

Copyright © 2026 **Md. Mehadi Hasan**.

This project is licensed under the [GNU General Public License v3.0](./LICENSE).

# 🛡️ FeedGuard

**AI-powered Chrome extension that protects your mental health on Facebook.**

FeedGuard watches your Facebook feed in real time and flags clickbait, toxic, and emotionally manipulative content — then shows you a weekly report of what you've been exposed to.

> University ML course project + portfolio piece.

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
| Dashboard         | Next.js 14 + TypeScript + Tailwind + Recharts |

---

## Project Structure

```
feedguard/
├── backend/        → FastAPI server + ML models
├── extension/       → Chrome extension (content script, popup, background)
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
chrome://extensions/ → Enable Developer Mode → Load unpacked → select /extension folder
```

> ⚠️ Backend must be running _before_ you use the extension on Facebook, or requests will fail.

---

## Current Status

| Feature                         | Status         |
| -------------------------------- | -------------- |
| Google Sign-In                   | ✅ Working     |
| Extension detects & sends posts  | ✅ Working     |
| Session tracking & dashboard     | ✅ Working     |
| Toxicity detection (real ML)     | ✅ Working     |
| Clickbait detection (real ML)    | 🚧 In progress |
| Emotion detection (real ML)      | 🚧 In progress |
| Political bias / echo chamber    | 🕒 Planned     |

---

## Documentation

This README is the quick-start. For deeper detail on any part of the project — database schema, API endpoints, ML model choices, debugging notes, decisions made along the way — see the **[`/z_docs`](./z_docs)** folder.

| Doc                          | Covers                                             |
| ----------------------------- | --------------------------------------------------- |
| `z_docs/database.md`          | Full Supabase schema, tables, RLS policies          |
| `z_docs/api.md`               | All backend endpoints, request/response shapes      |
| `z_docs/ml-roadmap.md`        | ML model plan, what's built vs. still placeholder    |
| `z_docs/extension.md`         | How the Chrome extension talks to the backend        |
| `z_docs/troubleshooting.md`   | Common errors and fixes hit during development       |

---

## Notes

- This is a solo student project — no paid APIs, no GPU. All ML runs on CPU with free/open-source models.
- Currently English-only; Bangla text in posts is a known limitation.

---

**Made by MD. Mehadi Hasan**
📧 mehadi.hasan.engr@gmail.com
