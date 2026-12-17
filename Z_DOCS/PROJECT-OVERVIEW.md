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

## The 5 signals, and how they handle three language paths

Each analyzed post or comment is scored by these signals. The backend first detects the
language path of the text (`bn` = Bangla script, `banglish` = romanized Bangla, `en` =
English) and routes to the matching model:

| Signal    | English                                  | Bangla (script)                     | Banglish (romanized)                         |
| --------- | ---------------------------------------- | ----------------------------------- | -------------------------------------------- |
| Toxicity  | `unitary/toxic-bert` (pretrained)        | Self-trained, Logistic Regression   | Self-trained: toxic/not + 9 toxic types      |
| Clickbait | Self-trained, Logistic Regression        | Self-trained, Random Forest         | not supported                                |
| Emotion   | Self-trained, Logistic Regression        | Self-trained, Logistic Regression   | Self-trained, Logistic Regression            |
| Fake News | Self-trained, ANN (MLP)                  | Self-trained, ANN (MLP)             | not supported                                |
| Sentiment | Calculated from the Emotion result: no separate model |||

See `ML-MODELS.md` for full detail on every model, dataset, and accuracy number, and
`DATA-PIPELINE.md` for how the training data was cleaned.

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

7. `scoring.py` decides whether to flag the text and why:
   → it is flagged if ANY of toxicity (≥ 0.70), clickbait (≥ 0.80) or fake news (≥ 0.80)
     reaches its own threshold, or if the weighted blend of the signals reaches 0.65.
     Strong negative emotion alone never flags; it is only reported.
   → comments are judged on toxicity and emotion only; Banglish needs one clearly strong
     signal. Every flag comes with human-readable "reasons".
   (Details: ML-MODELS.md → "How signals combine".)
   → It saves the scores to the "analyzed_posts" table in the database. The post text
     itself is NOT stored (the column is written as an empty string), and the fake_news
     score is not saved either (it is calculated fresh on every request).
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
- **Scam detection** is only a plan (a possible 6th signal). There is no scam code in
  `backend/` yet — see `ML-MODELS.md` for the plan.
- Trained model files (`.pkl`) are not committed to git (see `.gitignore`); they are
  created locally by the `train_*.py` scripts (see `SETUP-GUIDE.md`, part C).
- **Nothing was ever tested on a labelled Facebook feed.** See `analysis/limitation.md`
  for the full honest list and `analysis/output.md` for the real numbers.
- **Only text is read.** The extension does not access images, video or audio.
- **Fake news is a writing-style estimate, not a fact-check**, and it only runs on
  news-like text (15+ words and at least two news-reporting cues).
- **Text inside images is not analyzed.** The extension reads page text only, so quote
  cards and news cards with no caption are counted as "too short".
- The models were trained on **public datasets**, so accuracy on real Facebook feeds is
  lower than the test-set numbers. Some signals are weaker than others (Bangla emotion
  `fear`/`surprise`, Bangla clickbait labels are "sensational style"); see
  `ML-MODELS.md` → "Limitations".
