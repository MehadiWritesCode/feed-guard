# 01 — Project Overview

## What is FeedGuard?

FeedGuard is a **university ML course project and portfolio piece**. It is a Chrome
extension that watches your Facebook feed while you scroll, and uses AI to check if
each post is:

- **Toxic** (hateful, insulting, threatening)
- **Clickbait** (a sensational headline designed to trick you into clicking)
- **Emotionally negative** (posts that make you feel sad, angry, or afraid)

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
analysis, and draws a warning badge on harmful posts.

### 2. The Backend (`/backend`)
This is a **Python server** (built with FastAPI). It receives post text from the
extension, runs it through 3 AI models, calculates a "harmful score", saves the
result to the database, and sends the result back. It also has endpoints for
sessions, mood tracking, settings, and weekly reports.

### 3. The Frontend / Dashboard (`/frontend`)
This is a **Next.js website**. It has a login page (Google sign-in) and a dashboard
page that shows charts and stats — pulled from the backend, which pulls from the
database.

There is also a shared **Database** (Supabase / Postgres) that all data flows into.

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

6. The backend (main.py) runs the text through 4 signals:
   - toxicity.py   → toxic-bert model (pretrained)
   - clickbait.py  → self-trained Logistic Regression model
   - emotion.py    → self-trained Logistic Regression model
   - sentiment.py  → calculated from the emotion result (no separate model)

7. The backend combines these into one "harmful_score" and decides is_harmful (true/false).
   → It saves this to the "analyzed_posts" table in the database.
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

| Part               | Technology                                     |
| ------------------ | ----------------------------------------------- |
| Browser Extension   | JavaScript, Chrome Manifest V3                   |
| Backend API         | Python, FastAPI                                  |
| AI / ML Models      | HuggingFace Transformers, scikit-learn, joblib   |
| Database + Auth     | Supabase (Postgres database + Google OAuth login)|
| Dashboard Website    | Next.js 16, TypeScript, Tailwind CSS, Recharts   |

---

## Where each part physically runs

| Part      | Runs at                     |
| --------- | ---------------------------- |
| Backend   | `http://localhost:8000`      |
| Frontend  | `http://localhost:3000`      |
| Extension | Inside Chrome, on `facebook.com` and `localhost:3000` |
| Database  | Supabase cloud (not local — needs internet) |

---

## Known limitations (from the project's own README)

- **English only.** Bangla or mixed Bangla-English posts are not analyzed correctly yet.
- **No paid APIs, no GPU.** Everything runs on a normal CPU using free, open-source models.
- **Political bias / echo chamber detection** is planned but not built yet — you'll see
  a leftover `echo_chamber_score: 0` field in the API for this reason.
- **Clickbait and Emotion detection** are marked "in progress" in the main README, even
  though the models are trained and working — this likely means more testing / tuning
  is planned before calling them fully complete.
