# 08 — Setup Guide (Run It Locally)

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
   `02-DATABASE-SCHEMA.md` (`users`, `sessions`, `analyzed_posts`, `mood_tracking`,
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
`.pkl` model files are already included in `backend/models/`, so you can skip this.
If you do want to retrain:

```bash
# For the clickbait model, first download the CSV from Kaggle
# (see the link inside train_clickbait.py) and place it at backend/data/clickbait_data.csv
python train_clickbait.py

# For the emotion model, no manual download needed — it fetches the dataset automatically
python train_emotion.py
```

Start the server:

```bash
python main.py
```

You should see it running at `http://localhost:8000`. Test it by opening
`http://localhost:8000/health` in your browser — you should see:
```json
{ "status": "ok", "models": "loaded" }
```

> The first time you start the server, the toxicity model (`unitary/toxic-bert`)
> will download from HuggingFace — this can take 10–30 seconds and needs internet.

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
3. Go to `facebook.com` (a real, logged-in Facebook account) and scroll your feed.
   Open the browser console (F12 → Console tab) to watch FeedGuard's log messages
   (`🛡️`, `✅`, `📊` emojis mark its activity).
4. Go back to `http://localhost:3000/dashboard` and refresh — you should start
   seeing session data and post stats appear.

---

## Order matters — why

| If you skip this... | This happens |
| ---------------------- | ---------------- |
| Starting the backend first | The extension's requests to `localhost:8000` will fail (connection refused) |
| Signing in on the dashboard before visiting Facebook | The extension has no user ID yet, so `content.js` will keep polling and never start a session |
| Setting up Supabase tables first | The backend will crash or return errors on every database call |
