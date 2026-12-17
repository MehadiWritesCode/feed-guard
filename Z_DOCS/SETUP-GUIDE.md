# Setup Guide (run everything manually, step by step)

This guide lets a new person run FeedGuard on their own computer, and (optionally) rebuild the
models and the evaluation graphs. Follow the parts **in order**.

| Part | What | Needed to run the app? |
| ---- | ---- | ---------------------- |
| A | Create the Supabase project (database + Google login) | Yes |
| B | Run the backend, the dashboard and the extension | Yes |
| C | Rebuild the models from the raw datasets | Only if you want to retrain |
| D | Rebuild the graphs and metrics | Only if you want new graphs |
| E | Quick tests that need no server | Optional |

Commands are shown for **Windows PowerShell** (the author's setup) and for macOS/Linux.

---

## 0. What you need

- **Python 3.12** (the project was developed on 3.12; 3.10+ should work but is untested).
- **Node.js 20 or newer** (needed by Next.js 16) and npm.
- **Google Chrome** or another Chromium browser.
- A free **Supabase** account and a **Google Cloud** project (for Google sign-in).
- Internet on the first backend start: the English toxicity model (`unitary/toxic-bert`) is
  downloaded from HuggingFace once (a few hundred MB), and `torch` is a large install.
- Disk space for Python packages (a few GB with `torch`) and, for training, the datasets.

The whole project runs on a normal CPU. No GPU and no paid API is needed.

---

## Part A — Supabase (database + Google login)

### A1. Create the project

1. Go to [supabase.com](https://supabase.com) → **New project**. Save the database password.
2. Open **Project Settings → API** and copy:
   - **Project URL** → `SUPABASE_URL`
   - **anon public key** → `NEXT_PUBLIC_SUPABASE_ANON_KEY` (frontend)
   - **service_role key** → `SUPABASE_KEY` (backend only; **never** put it in the frontend or in git)

### A2. Create the tables

Open **SQL Editor → New query**, paste the script below and run it.

> This script was **rebuilt from the code** (`backend/main.py` and
> `frontend/types/database.types.ts`), not exported from the author's Supabase project. It
> contains everything the app reads and writes. The author's real project may have extra
> columns or policies.

```sql
-- 1) users: one row per Supabase Auth user
create table public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  username text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- create the row automatically when someone signs in for the first time
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.users (id, email, username)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'full_name', new.email))
  on conflict (id) do nothing;
  return new;
end; $$;

create trigger on_auth_user_created
after insert on auth.users
for each row execute function public.handle_new_user();

-- (only if someone already signed in before this trigger existed)
insert into public.users (id, email)
select id, email from auth.users on conflict (id) do nothing;

-- 2) sessions
create table public.sessions (
  id uuid primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  start_time timestamptz,
  end_time timestamptz,
  total_screen_time integer,              -- minutes
  posts_analyzed integer default 0,
  harmful_posts_count integer default 0,
  created_at timestamptz default now()
);

-- 3) analyzed_posts (one row per analysed post OR comment; text is not stored)
create table public.analyzed_posts (
  id uuid primary key,
  session_id uuid not null references public.sessions(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  post_text text,                          -- always written as ''
  clickbait_score double precision,
  toxicity_score double precision,
  emotion_label text,
  sentiment_score double precision,
  is_harmful boolean,
  political_bias double precision,         -- reserved, never filled
  created_at timestamptz default now()
);

-- 4) mood_tracking
create table public.mood_tracking (
  id uuid primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  mood_score integer check (mood_score between 0 and 100),
  content_exposure text,
  date date,
  created_at timestamptz default now()
);

-- 5) user_settings
create table public.user_settings (
  id uuid primary key,
  user_id uuid not null unique references public.users(id) on delete cascade,
  auto_analyze boolean default true,
  show_badges boolean default true,
  min_confidence double precision default 0.5,
  detox_mode boolean default false,
  detox_start_time timestamptz,
  detox_end_time timestamptz,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- 6) weekly_reports (exists in the design; nothing writes to it yet)
create table public.weekly_reports (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  week_start date,
  week_end date,
  total_posts_analyzed integer,
  harmful_content_detected integer,
  average_screen_time double precision,
  addiction_risk double precision,
  echo_chamber_score double precision,
  mood_trend text,
  created_at timestamptz default now()
);

-- Safe default: turn row-level security ON with no policies.
-- The dashboard uses Supabase only for login, and the backend uses the service_role key,
-- which bypasses these rules. Nobody else can read the tables with the public anon key.
alter table public.users          enable row level security;
alter table public.sessions       enable row level security;
alter table public.analyzed_posts enable row level security;
alter table public.mood_tracking  enable row level security;
alter table public.user_settings  enable row level security;
alter table public.weekly_reports enable row level security;
```

Every column is explained in [`database/DATABASE-SCHEMA.md`](./database/DATABASE-SCHEMA.md).

### A3. Turn on Google sign-in

1. In Google Cloud Console create an **OAuth client ID** (type *Web application*).
2. As **Authorized redirect URI** use the one shown in Supabase under
   **Authentication → Providers → Google** (it looks like
   `https://<your-project>.supabase.co/auth/v1/callback`).
3. Paste the Google *Client ID* and *Client secret* into that Supabase page and enable it.
4. In **Authentication → URL Configuration** set **Site URL** to `http://localhost:3000` and add
   `http://localhost:3000/dashboard` to **Redirect URLs** (the login button redirects there).

---

## Part B — Run the app

Open **two terminals** (backend and dashboard), then load the extension. Order matters: the
backend must be running before the extension is used on Facebook.

### B1. Backend (terminal 1)

```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1          # macOS/Linux:  source venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key
```

(`config.py` also reads `API_PORT` and `API_HOST`, but `main.py` does not use them. The server
always listens on **port 8000**.)

Make sure `backend/models/` contains the trained `.pkl` files. If it does not, do **Part C** first.

Start the server (either command works):

```powershell
python main.py
# or
python -m uvicorn main:app
```

Check it: open <http://localhost:8000/health>. You should see
`{"status":"ok","models":"loaded"}`.

Watch the terminal on start-up. Every model prints `loaded` or `Failed to load ...`. A model that
failed to load does **not** stop the server; it silently returns `0.0` (see
[`TROUBLESHOOTING.md`](./TROUBLESHOOTING.md)).

> The `"models":"loaded"` text on `/health` is fixed; it does not check the models. The startup
> log is the real check.

### B2. Dashboard (terminal 2)

```powershell
cd frontend
npm install
```

Create `frontend/.env.local`:

```
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-public-key
NEXT_PUBLIC_API_URL=http://localhost:8000
```

```powershell
npm run dev
```

Open <http://localhost:3000>. Click **Sign in with Google** and confirm you reach `/dashboard`.

### B3. Chrome extension

1. Open `chrome://extensions/`.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked** and choose the `extensions/` folder.
4. Pin the FeedGuard icon if you like.

After code changes, press the reload icon on the extension card **and** reload the Facebook tab.

### B4. Try it

1. Sign in at <http://localhost:3000> in the **same Chrome profile** that has the extension.
   Landing on `/dashboard` sends your user ID to the extension.
2. Open `facebook.com` (logged in) and scroll. A green pill `FeedGuard · N analyzed · M flagged`
   appears bottom-left. Click it to see every analysed post/comment, its scores and why it was
   (or was not) flagged.
3. Go back to <http://localhost:3000/dashboard> and refresh to see sessions and totals.

If the pill says "Not logged in", repeat step 1 and reload the Facebook tab. If it says
"Backend unreachable", the backend is not running on port 8000.

**What to expect:** only the text of posts and comments is analysed. Images, video and Reels are
not (the extension has no access to them). The numbers are model estimates, not facts. Read
[`analysis/limitation.md`](./analysis/limitation.md) and [`analysis/output.md`](./analysis/output.md).

### Order matters

| If you skip this...                                  | This happens |
| ---------------------------------------------------- | ------------ |
| Start the backend after using the extension          | requests to `localhost:8000` fail (connection refused) |
| Sign in on the dashboard before opening Facebook     | the extension has no user ID, so no session starts |
| Create the tables before the first request           | every database call returns an error |

---

## Part C — Rebuild the models (optional)

Do this only if the `.pkl` files are not in `backend/models/` or you want to retrain. Training
**overwrites** existing `.pkl` files. Everything below runs from `backend/` with the virtual
environment active.

### C1. Extra packages

```powershell
pip install matplotlib openpyxl
```

(`matplotlib` draws the graphs; `openpyxl` reads the two Banglish `.xlsx` datasets.
`train_emotion.py` also uses the `datasets` package, which is already in `requirements.txt`.)

### C2. Back up the current models (recommended)

```powershell
mkdir backup_old
copy models\*.pkl backup_old\
copy train_*.py backup_old\
copy models\bn_text_utils.py backup_old\
copy models\fake_news.py backup_old\
```

macOS/Linux: `mkdir backup_old && cp models/*.pkl train_*.py models/bn_text_utils.py models/fake_news.py backup_old/`

### C3. Put the raw datasets in `backend/data/`

The datasets are **not** in the repository. Download them yourself (links and licences:
root `README.md` → "Datasets & Credits") and arrange them like this:

```
backend/data/
├── bangla/                    train_cleaned.csv, val_cleaned.csv, test_cleaned.csv   (Bangla fake news)
├── bangla_clickbait/          train.csv, dev.csv, test.csv
├── bangla_emotion/            Train.csv, Val.csv, Test.csv
├── bangla_hate/               bengali_hate_speech.csv
├── bangla_banglish_emotion/   Bengali_Banglish_80K_Dataset.xlsx
├── banglish_toxicity/         Banglish.xlsx
├── english/                   WELFake_Dataset.csv
└── clickbait_data.csv         (English clickbait)
```

English emotion needs no manual download (`train_emotion.py` fetches `dair-ai/emotion`).
Details of each dataset and the cleaning: [`backend/DATA-PIPELINE.md`](./backend/DATA-PIPELINE.md).

### C4. Clean the data

```powershell
python prepare_all.py --data-dir data --out-dir data/clean
```

Every dataset must print `leak=0`. A summary of what was removed is saved in
`data/clean/prepare_report.json`. Useful options: `--only fakenews_en,clickbait_bn`,
`--fake-labels-bn 0,1,2`, `--bn-fake-conflict drop|max`.

### C5. Train

| Script | Reads | Needs |
| ------ | ----- | ----- |
| `python train_fake_news_en.py`      | `data/clean/fakenews_en_*.csv`  | C4 |
| `python train_fake_news_bn.py`      | `data/clean/fakenews_bn_*.csv`  | C4 |
| `python train_clickbait.py`         | `data/clean/clickbait_en_*.csv` | C4 |
| `python train_clickbait_bn.py`      | `data/clean/clickbait_bn_*.csv` | C4 |
| `python train_emotion_bn.py`        | `data/clean/emotion_bn_*.csv`   | C4 |
| `python train_toxicity_bn.py`       | `data/clean/hate_bn_*.csv`      | C4 |
| `python train_toxicity_banglish.py` | `data/banglish_toxicity/Banglish.xlsx` | C3 only |
| `python train_emotion_banglish.py`  | `data/bangla_banglish_emotion/*.xlsx`  | C3 only |
| `python train_emotion.py`           | downloads `dair-ai/emotion`     | internet |

All of them write straight into `backend/models/`. Each script says exactly which file it is
missing. Plan roughly **1.5–4 hours** for the six cleaned-data models on a laptop CPU; the
slow part is comparing 7–9 algorithms.

Rules that avoid hidden bugs:

- Retrain the **four Bangla models together** (fake news, clickbait, emotion, hate) after any
  change to `models/bn_text_utils.py` or `clean_text()` in `prepare_all.py`. The two must stay
  identical.
- `train_emotion_bn.py` saves `emotion_labels_bn.pkl` itself. Do **not** relabel emotions by
  hand afterwards.
- Do not retrain the Banglish models with the current cleaner unless you also pass
  `--banglish-normalizer current` when making reports (see Part D).

More: [`backend/TRAINING-GUIDE.md`](./backend/TRAINING-GUIDE.md).

### C6. Restart the backend

Stop it (Ctrl+C) and start it again so the new models load. Check the startup log for `loaded`.

---

## Part D — Rebuild the graphs and metrics (optional)

From `backend/` (needs the models and `data/clean/`, plus the two `.xlsx` files for Banglish):

```powershell
python ../scripts/generate_reports.py                          # all 8 models
python ../scripts/generate_reports.py --only emotion_bn,hate_bn
python ../scripts/generate_reports.py --banglish-normalizer current   # only after retraining the Banglish models
```

The output goes to `Z_DOCS/figures/02_models/<model>/` (confusion matrices, ROC/PR curves,
threshold analysis, `metrics.json`, ...). A model whose files are missing prints `SKIP`.
How to read each graph: [`EVALUATION-REPORTS.md`](./EVALUATION-REPORTS.md).

---

## Part E — Quick tests with no server

From `backend/` (the models must be present; the first run loads `toxic-bert`):

```powershell
python test_pipeline.py     # every signal + the final flag for 14 sample texts
python test_gate.py         # emotion + sentiment with the reliability gate
```

Check one model by hand:

```powershell
python -c "from models.emotion import predict; r=predict('আজ আমার মন খুব খারাপ'); print(r['dominant_emotion'], r['emotion_confidence'])"
```

---

## Settings you can change (environment variables, all optional)

Set them in `backend/.env` before starting the server.

| Variable | Default | Meaning |
| -------- | ------- | ------- |
| `TOXICITY_BANGLISH_THRESHOLD` | `0.80` | score needed to flag Banglish toxicity |
| `FLAG_SOFT_TOXIC_TYPES` | `0` | `1` = also flag Banglish "troll / political chaos" comments |
| `TOXICITY_TYPE_MIN_PROB` / `TOXICITY_SERIOUS_MIN_PROB` | `0.40` / `0.50` | minimum type probability (soft / abuse types) |
| `EMOTION_EN_MIN_TOP`, `EMOTION_BN_MIN_TOP`, `EMOTION_BANGLISH_MIN_TOP` | `0.35`, `0.35`, `0.40` | top probability needed to trust an emotion |
| `EMOTION_EN_MIN_MARGIN` (and `_BN_`, `_BANGLISH_`) | `0.10` | lead over the second emotion needed |
| `FAKE_NEWS_MIN_CUES` | `2` | news cues needed before fake news is scored (`0` = off) |

The other thresholds (toxicity 0.70, clickbait 0.80, fake news 0.80, blend 0.65) are constants at
the top of `backend/scoring.py`.

---

## Stopping and cleaning up

- Stop the backend and the dashboard with **Ctrl+C**.
- Remove the extension at `chrome://extensions/`.
- Never commit `.env` files, `.pkl` files or `backend/data/`. They are in `.gitignore`.
