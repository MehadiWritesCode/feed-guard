# Setup Guide (Run It Locally)

This is a step-by-step guide to get all 3 parts of FeedGuard running on your own
computer. Do the steps **in this order** — the backend must be ready before the
extension will work.

---

## Before you start — what you need

- **Python 3.10+** installed
- **Node.js 18+** installed (for the frontend)
- **Google Chrome** (or any Chromium-based browser)
- A free **Supabase** project (for the database + Google login)
- A `.env` file with your own Supabase keys (not included in this zip, for security)

---

## Step 1 — Set up Supabase

1. Create a free project at [supabase.com](https://supabase.com).
2. In your Supabase project, create the 6 tables described in
   `DATABASE-SCHEMA.md` (`users`, `sessions`, `analyzed_posts`, `mood_tracking`,
   `user_settings`, `weekly_reports`). You can do this using the Supabase Table
   Editor, or by writing your own SQL migration.
3. Enable **Google OAuth** under Authentication → Providers, and follow Supabase's
   instructions to connect a Google Cloud OAuth client.
4. Copy your **Project URL** and **anon public key** — you'll need both for the
   `.env` files in the next steps.

---

## Step 2 — Start the backend

```bash
cd backend
```

Create a Python virtual environment (recommended, keeps packages isolated):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

Install all required packages:

```bash
pip install -r requirements.txt
```

Create a file named `.env` inside `backend/` with:

```
SUPABASE_URL=your-project-url-here
SUPABASE_KEY=your-anon-or-service-key-here
API_PORT=8000
API_HOST=0.0.0.0
```

**(Optional, only if you want to retrain the AI models yourself)** — the trained
`.pkl` model files should already be in `backend/models/` if you cloned the real
repo (not a zip export — see the warning in `BACKEND-FILES-EXPLAINED.md` about
`.pkl` files being gitignored). If they're all there, skip straight to
**Start the server** below.

To retrain, follow **`TRAINING-GUIDE.md`**. In short:

1. `pip install matplotlib openpyxl` (extra packages for the graphs and the `.xlsx`
   datasets).
2. Put the raw datasets in `backend/data/` (layout in `DATA-PIPELINE.md`).
3. Clean them: `python prepare_all.py --data-dir data --out-dir data/clean`
4. Train (the first six read `data/clean/`):

| Script                         | Needs                                                  | Run with                              |
| ------------------------------ | ------------------------------------------------------ | ------------------------------------- |
| `train_fake_news_en.py`        | `data/clean/fakenews_en_*.csv`                         | `python train_fake_news_en.py`        |
| `train_fake_news_bn.py`        | `data/clean/fakenews_bn_*.csv`                         | `python train_fake_news_bn.py`        |
| `train_clickbait.py`           | `data/clean/clickbait_en_*.csv`                        | `python train_clickbait.py`           |
| `train_clickbait_bn.py`        | `data/clean/clickbait_bn_*.csv`                        | `python train_clickbait_bn.py`        |
| `train_emotion_bn.py`          | `data/clean/emotion_bn_*.csv`                          | `python train_emotion_bn.py`          |
| `train_toxicity_bn.py`         | `data/clean/hate_bn_*.csv`                             | `python train_toxicity_bn.py`         |
| `train_toxicity_banglish.py`   | `data/banglish_toxicity/Banglish.xlsx`                 | `python train_toxicity_banglish.py`   |
| `train_emotion_banglish.py`    | `data/bangla_banglish_emotion/*.xlsx`                  | `python train_emotion_banglish.py`    |
| `train_emotion.py`             | nothing manual, downloads `dair-ai/emotion`            | `python train_emotion.py`             |

Each script tells you exactly what file it is missing and where to put it. All of them
write straight into `backend/models/`. **Retrain the four Bangla models together**, and
back up your `.pkl` files first (training overwrites them).

> **Security:** never commit your `.env` files. `.env` and `backend/.env` are in
> `.gitignore`. If a `.env` was ever committed, untrack it (`git rm --cached`) and rotate
> the keys in Supabase; the old commits still contain them.

Start the server:

```bash
python main.py
```

You should see it running at `http://localhost:8000`. Test it by opening
`http://localhost:8000/health` in your browser — you should see:

```json
{ "status": "ok", "models": "loaded" }
```

> The first time you start the server, the English toxicity model
> (`unitary/toxic-bert`) will download from HuggingFace — this can take 10–30
> seconds and needs internet. The Bangla toxicity model, and every other model,
> loads instantly from its local `.pkl` file (no internet needed for those).

**Quick check that both languages are working:** watch the terminal on startup for
lines like `✅ Bangla clickbait model loaded`, `✅ English emotion model loaded`,
etc. If any of these print a `❌ Failed to load ...` line instead, that specific
model will silently return `0.0` for every prediction rather than crashing the
server — see `TROUBLESHOOTING.md`.

---

## Step 3 — Start the frontend

Open a **new terminal** (keep the backend running in the first one):

```bash
cd frontend
npm install
```

Create a file named `.env.local` inside `frontend/` with:

```
NEXT_PUBLIC_SUPABASE_URL=your-project-url-here
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key-here
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the dev server:

```bash
npm run dev
```

Open `http://localhost:3000` — you should see the FeedGuard login page. Try signing
in with Google to confirm Supabase auth is working before moving on.

---

## Step 4 — Load the Chrome extension

1. Open Chrome and go to `chrome://extensions/`.
2. Turn on **Developer mode** (top-right toggle).
3. Click **Load unpacked**.
4. Select the `extensions` folder from this project.
5. You should see the FeedGuard icon appear in your Chrome toolbar.

---

## Step 5 — Try it out

1. With the backend (`localhost:8000`) and frontend (`localhost:3000`) both running,
   go to `http://localhost:3000` and sign in with Google.
2. Once you land on `/dashboard`, your login is now shared with the extension
   automatically (via `app-injector.js`).
3. Go to `facebook.com` (a real, logged-in Facebook account) and scroll your feed —
   English or Bangla posts both work. Open the browser console (F12 → Console tab)
   to watch FeedGuard's log messages (`🛡️`, `✅`, `📊` emojis mark its activity).
4. Go back to `http://localhost:3000/dashboard` and refresh — you should start
   seeing session data and post stats appear.

---

## Order matters — why

| If you skip this...                                  | This happens                                                                                  |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Starting the backend first                           | The extension's requests to `localhost:8000` will fail (connection refused)                   |
| Signing in on the dashboard before visiting Facebook | The extension has no user ID yet, so `content.js` will keep polling and never start a session |
| Setting up Supabase tables first                     | The backend will crash or return errors on every database call                                |
