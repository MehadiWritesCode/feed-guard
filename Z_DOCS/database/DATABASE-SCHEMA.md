# Database Schema

FeedGuard's database runs on **Supabase**, which is Postgres (a SQL database) plus
built-in Google login. This doc explains every table.

> ⚠️ **Honesty note:** This repository does not include a `.sql` migration
> file with the actual `CREATE TABLE` statements or Row Level Security (RLS) policies.
> The information below is rebuilt from `frontend/types/database.types.ts`, which is
> an auto-generated file that mirrors whatever exists in the real Supabase project.
> If you need the _exact_ RLS rules, check them directly inside your Supabase project
> dashboard under **Authentication → Policies**.

---

## Table map (how tables connect)

```
users (Supabase Auth users)
 │
 ├──< sessions            (one user has many browsing sessions)
 │      │
 │      └──< analyzed_posts  (one session has many analyzed posts)
 │
 ├──< analyzed_posts       (also linked directly to user_id)
 ├──< mood_tracking        (one user has many daily mood entries)
 ├──< user_settings        (one user has exactly one settings row)
 └──< weekly_reports       (one user has many weekly report snapshots)
```

`<` means "many". For example, `users ──< sessions` means one user can have many sessions.

---

## 1. `users`

Stores basic profile info for each signed-in person. Likely backed by Supabase Auth.

| Column       | Type      | Meaning                                                     |
| ------------ | --------- | ----------------------------------------------------------- |
| `id`         | uuid      | Unique ID for the user (the "user_id" used everywhere else) |
| `email`      | text      | The user's email address (required)                         |
| `username`   | text      | Optional display name                                       |
| `created_at` | timestamp | When the account was created                                |
| `updated_at` | timestamp | When the account was last updated                           |

---

## 2. `sessions`

One row = one Facebook browsing session (from opening Facebook to closing the tab).

| Column                | Type      | Meaning                                               |
| --------------------- | --------- | ----------------------------------------------------- |
| `id`                  | uuid      | Unique session ID                                     |
| `user_id`             | uuid      | Which user this session belongs to (links to `users`) |
| `start_time`          | timestamp | When the session started                              |
| `end_time`            | timestamp | When the session ended (null while still active)      |
| `total_screen_time`   | number    | Minutes spent browsing, filled in when session ends   |
| `posts_analyzed`      | number    | How many posts were checked during this session       |
| `harmful_posts_count` | number    | How many of those posts were flagged as harmful       |
| `created_at`          | timestamp | When this row was created in the database             |

---

## 3. `analyzed_posts`

One row = one Facebook post that was scanned by the AI models.

| Column            | Type      | Meaning                                                                         |
| ----------------- | --------- | ------------------------------------------------------------------------------- |
| `id`              | uuid      | Unique ID for this analyzed post                                                |
| `session_id`      | uuid      | Which session this post was seen during (links to `sessions`)                   |
| `user_id`         | uuid      | Which user saw this post (links to `users`)                                     |
| `post_text`       | text      | Always an **empty string**. For privacy `main.py` does not store the post text (it is analysed live and thrown away) |
| `clickbait_score` | number    | 0 to 1 — how "clickbait-y" the post is                                          |
| `toxicity_score`  | number    | 0 to 1 — how toxic the post's language is                                       |
| `emotion_label`   | text      | The dominant emotion detected (e.g. "sadness", "joy")                           |
| `sentiment_score` | number    | positive score minus negative score (can be negative)                           |
| `is_harmful`      | boolean   | true/false — did a signal cross its threshold, or the blend cross 0.65? (`scoring.py`) |
| `political_bias`  | number    | Reserved column for a **future** feature (not built yet — always empty for now) |
| `created_at`      | timestamp | When this row was saved                                                         |

> 💡 Note: `political_bias` exists in the database already, ready for the "planned"
> political bias / echo chamber feature mentioned in the main README — the column is
> there, but no code currently fills it in.

> ⚠️ Note: `main.py` inserts a `toxicity_score` column and the weekly report reads it, but
> `frontend/types/database.types.ts` (auto-generated) does not list it. Make sure your
> Supabase `analyzed_posts` table really has a `toxicity_score` column, then regenerate the
> types file.

> ⚠️ Note: one row is saved for every analysed **post and comment**, and there is no
> `content_type` column, so the two cannot be told apart later. `clickbait_score` is also
> saved for comments and Banglish text, where the value has no meaning.

> ⚠️ Note: the backend now also calculates a **fake news score** for every post
> (see `ML-MODELS.md` and `BACKEND-API.md`), and it can trigger a flag
> (see `scoring.py`) — but there is **no `fake_news_score` column in this table**. `main.py`
> computes it fresh on every `/analyze/clickbait` request and returns it in the
> response, but never writes it to `analyzed_posts`. If you want fake-news history
> to show up in the weekly report or dashboard later, this table will need a new
> `fake_news_score` column and `main.py`'s insert will need to include it.

> 🕒 There is also no `scam_score` column yet — the scam detection model
> (see `ML-MODELS.md`) is still being trained and isn't wired into the backend.
> Add a `scam_score` column here once it is.

---

## 4. `mood_tracking`

One row = one day's self-reported mood entry from the user (not from AI — the user
tells the app how they feel).

| Column             | Type      | Meaning                                            |
| ------------------ | --------- | -------------------------------------------------- |
| `id`               | uuid      | Unique ID for this mood entry                      |
| `user_id`          | uuid      | Which user this belongs to (links to `users`)      |
| `mood_score`       | number    | 0 to 100 — how the user says they feel that day    |
| `content_exposure` | text      | Optional note about what content they saw that day |
| `date`             | date      | Which calendar day this entry is for               |
| `created_at`       | timestamp | When this row was saved                            |

---

## 5. `user_settings`

One row per user — their app preferences.

| Column             | Type      | Meaning                                                         |
| ------------------ | --------- | --------------------------------------------------------------- |
| `id`               | uuid      | Unique ID for this settings row                                 |
| `user_id`          | uuid      | Which user owns these settings (one-to-one link to `users`)     |
| `auto_analyze`     | boolean   | Should posts be analyzed automatically? (default: true)         |
| `show_badges`      | boolean   | Should warning badges appear on Facebook? (default: true)       |
| `min_confidence`   | number    | Minimum confidence score before flagging content (default: 0.5) |
| `detox_mode`       | boolean   | A "digital detox" toggle (default: false)                       |
| `detox_start_time` | text/time | When detox mode should start (feature scaffolding)              |
| `detox_end_time`   | text/time | When detox mode should end (feature scaffolding)                |
| `created_at`       | timestamp | When settings were first created                                |
| `updated_at`       | timestamp | When settings were last changed                                 |

> 💡 `detox_start_time` / `detox_end_time` exist as columns, but there's no backend
> logic yet that actually enforces a detox schedule — this is scaffolding for a
> future feature.

---

## 6. `weekly_reports`

A **saved snapshot** of a user's stats for one week. (Note: the current backend code
in `main.py` computes the weekly report _live_ on each request instead of reading
from this table — see `04-BACKEND-FILES-EXPLAINED.md` for details. This table may be
intended for caching or historical archiving.)

| Column                     | Type      | Meaning                                                        |
| -------------------------- | --------- | -------------------------------------------------------------- |
| `id`                       | uuid      | Unique ID for this report                                      |
| `user_id`                  | uuid      | Which user this report belongs to                              |
| `week_start`               | date      | First day of the reported week                                 |
| `week_end`                 | date      | Last day of the reported week                                  |
| `total_posts_analyzed`     | number    | Total posts checked that week                                  |
| `harmful_content_detected` | number    | Total harmful posts found that week                            |
| `average_screen_time`      | number    | Average minutes of screen time that week                       |
| `addiction_risk`           | number    | A calculated risk score (harmful ÷ total posts)                |
| `echo_chamber_score`       | number    | Reserved for the future "echo chamber" feature (not built yet) |
| `mood_trend`               | text      | "improving" / "declining" / "neutral"                          |
| `created_at`               | timestamp | When this report row was saved                                 |

---

## Quick reference: which table does each backend endpoint touch?

| Endpoint                         | Tables it reads/writes                                                                  |
| -------------------------------- | --------------------------------------------------------------------------------------- |
| `POST /sessions/start`           | writes to `sessions`                                                                    |
| `POST /analyze/clickbait`        | writes to `analyzed_posts`                                                              |
| `GET /report/weekly`             | reads `sessions`, `analyzed_posts`, `mood_tracking` (does **not** use `weekly_reports`) |
| `GET /sessions`                  | reads `sessions`                                                                        |
| `POST /sessions/{id}/end`        | updates `sessions`                                                                      |
| `GET /mood`, `POST /mood`        | reads/writes `mood_tracking`                                                            |
| `GET /settings`, `PUT /settings` | reads/writes `user_settings`                                                            |
