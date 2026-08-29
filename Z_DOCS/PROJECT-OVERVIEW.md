# 01 — Project Overview

## What is FeedGuard?

FeedGuard is a **university ML course project and portfolio piece**. It is a Chrome
extension that watches your Facebook feed while you scroll, and uses AI to check if
each post is:

- **Toxic** (hateful, insulting, threatening)
- **Clickbait** (a sensational headline designed to trick you into clicking)
- **Emotionally negative** (posts that make you feel sad, angry, or afraid)
- **Fake news** (false or misleading information)

FeedGuard works on posts written in **English or Bangla** — the backend looks at the
text and automatically picks the right model for the language.

If a post looks harmful, FeedGuard puts a warning badge on it right inside Facebook,
and sends you a Chrome notification. Every week, you can open a dashboard website to
see a report: how many posts you saw, how many were harmful, your screen time, and
your mood trend.

---

## The 3 main parts

FeedGuard has three separate programs that work together:

### 1. The Chrome Extension (`/extensions`)

This is JavaScript code that runs **inside your browser**, directly on facebook.com.
It reads the text of posts on your screen, sends that text to the backend for
analysis, and draws a warning badge on harmful posts. It does not care what language
the post is in — that decision happens entirely on the backend.

### 2. The Backend (`/backend`)

This is a **Python server** (built with FastAPI). It receives post text from the
extension, runs it through **5 signals** (see below), calculates a "harmful score",
saves the result to the database, and sends the result back. It also has endpoints
for sessions, mood tracking, settings, and weekly reports.

### 3. The Frontend / Dashboard (`/frontend`)

This is a **Next.js website**. It has a login page (Google sign-in) and a dashboard
page that shows charts and stats — pulled from the backend, which pulls from the
database.

There is also a shared **Database** (Supabase / Postgres) that all data flows into.

---

## The 5 signals, and how they handle two languages

Each analyzed post is scored by these signals. Every one of them (except Sentiment)
checks the script of the text first, then routes to a separate English model or a
separate Bangla model:

| Signal    | English model                                                                      | Bangla model                                   |
| --------- | ---------------------------------------------------------------------------------- | ---------------------------------------------- |
| Toxicity  | `unitary/toxic-bert` (pretrained, downloaded from HuggingFace)                     | Self-trained TF-IDF (word + char) + classifier |
| Clickbait | Self-trained TF-IDF + Logistic Regression                                          | Self-trained TF-IDF (word + char) + classifier |
| Emotion   | Self-trained TF-IDF + Logistic Regression                                          | Self-trained TF-IDF (word + char) + classifier |
| Fake News | Self-trained TF-IDF + classifier                                                   | Self-trained TF-IDF + classifier               |
| Sentiment | Calculated from the Emotion result — no separate model, no language routing needed |

See `ML-MODELS.md` for full detail on every model, dataset, and accuracy number.

---

## How data flows (step by step)

Here is what happens when you scroll Facebook with FeedGuard installed:

```
1. You log in at the FeedGuard dashboard (localhost:3000) with Google.
   → Supabase creates a session and gives you a user ID (UUID).

2. The dashboard page sends your user ID to the extension
   using a browser "postMessage" (page → app-injector.js → background.js).
   → The extension now knows who you are.

3. You open Facebook. content.js (the extension's content script) starts running.
   → It calls POST /sessions/start to tell the backend "a new browsing session began".

4. As you scroll, content.js finds new posts using a MutationObserver
   (a browser tool that detects when new HTML appears on the page).

5. For each new post, content.js reads the text and sends it to the backend:
   POST /analyze/clickbait  { text, user_id, session_id }
   (content.js does not know or care what language the post is in.)

6. The backend (main.py) checks the script of the text and runs it through 5 signals:
   - toxicity.py   → toxic-bert (English) or self-trained model (Bangla)
   - clickbait.py  → self-trained model, English or Bangla version
   - emotion.py    → self-trained model, English or Bangla version
   - sentiment.py  → calculated from the emotion result (no separate model)
   - fake_news.py  → self-trained model, English or Bangla version

7. The backend combines these into one "harmful_score":
   harmful_score = 0.25 × clickbait + 0.35 × toxicity + 0.2 × negative_emotion + 0.2 × fake_news
   → It decides is_harmful (true if harmful_score > 0.6).
   → It saves the result to the "analyzed_posts" table in the database
     (the fake_news score is used in the formula but is NOT saved to the database —
     it is calculated fresh on every request).
   → It sends the result back to the extension.

8. If the post is harmful, content.js:
   - draws a red warning badge on the post
   - tells background.js to update the extension icon badge
   - tells background.js to show a desktop notification

9. When you leave Facebook, content.js sends final stats to the backend:
   POST /sessions/{id}/end  { screen_time_minutes, posts_analyzed, harmful_posts_count }

10. Later, you open the dashboard again. It calls:
    GET /report/weekly, GET /sessions, GET /mood
    → and draws your weekly charts.
```

---

## Tech stack (what's built with what)

| Part              | Technology                                        |
| ----------------- | ------------------------------------------------- |
| Browser Extension | JavaScript, Chrome Manifest V3                    |
| Backend API       | Python, FastAPI                                   |
| AI / ML Models    | HuggingFace Transformers, scikit-learn, joblib    |
| Database + Auth   | Supabase (Postgres database + Google OAuth login) |
| Dashboard Website | Next.js 16, TypeScript, Tailwind CSS, Recharts    |

---

## Where each part physically runs

| Part      | Runs at                                               |
| --------- | ----------------------------------------------------- |
| Backend   | `http://localhost:8000`                               |
| Frontend  | `http://localhost:3000`                               |
| Extension | Inside Chrome, on `facebook.com` and `localhost:3000` |
| Database  | Supabase cloud (not local — needs internet)           |

---

## Known limitations (current)

- **No paid APIs, no GPU.** Everything runs on a normal CPU using free, open-source
  models.
- **Political bias / echo chamber detection** is planned but not built yet — you'll
  see a leftover `echo_chamber_score: 0` field in the API for this reason.
- **Scam detection** is being trained as a 6th signal (a course project extension on
  top of the original 5). It is not wired into `main.py` yet — see
  `ML-MODELS.md` for the plan.
- Model files (`.pkl`) are excluded from git by `.gitignore` — if you get this
  project as a zip/export instead of cloning the repo, double-check that all the
  `.pkl` files in `backend/models/` actually came with it (see `TROUBLESHOOTING.md`).
