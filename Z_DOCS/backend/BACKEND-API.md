# 03 — Backend API Reference

This is every endpoint in `backend/main.py`, explained simply. The backend runs at
`http://localhost:8000` when started locally.

All endpoints return JSON. There is **no authentication check** on the backend itself —
the frontend gets the real logged-in user ID from Supabase Auth and passes it in
(the backend trusts whatever `user_id` it is given), and CORS allows every origin. Do not
deploy this publicly as it is — see `analysis/limitation.md` → "Privacy and security".

---

## `GET /health`

**Purpose:** Simple check to confirm the server is running.

**Request:** No parameters needed.

**Response:**

```json
{ "status": "ok", "models": "loaded" }
```

---

## `POST /sessions/start`

**Purpose:** Called when a user opens Facebook — creates a new browsing session.

**Request (query parameter):**

```
POST /sessions/start?user_id=abc123
```

**What happens internally:**

- A new random session ID (UUID) is generated.
- A new row is created in the `sessions` table with `posts_analyzed: 0` and
  `harmful_posts_count: 0`.

**Response:**

```json
{ "session_id": "generated-uuid-here", "status": "started" }
```

---

## `POST /analyze/clickbait`

**Purpose:** Despite the name, this is the **main analysis endpoint** — it runs a
post through _all 5_ signals (toxicity, clickbait, emotion, sentiment, fake news),
not just clickbait. The name is a little misleading; it's really "analyze post".
This one endpoint handles **English, Bangla and Banglish** text — each model checks the
text internally and routes to the right language version on its own (`lang` in the
response says which). The extension does not need to tell the backend the language.

**Request (JSON body):**

```json
{
  "text": "the post's text",
  "user_id": "abc123",
  "session_id": "session-uuid",
  "content_type": "post"
}
```

`content_type` is optional: `"post"` (default) or `"comment"`. For comments, only the
toxicity and emotion signals count (clickbait and fake news make no sense on a one-line
reply).

**What happens internally:**

1. Runs the text through `toxicity.predict()`, `clickbait.predict()`,
   `emotion.predict()`, and `fake_news.predict()`.
2. Feeds the emotion result into `sentiment.predict()`.
3. `scoring.score_post()` decides the outcome. The text is flagged (`is_harmful: true`) if
   **any** of toxicity (≥ 0.70, Banglish ≥ 0.80), clickbait (≥ 0.80) or fake news (≥ 0.80)
   reaches its own threshold, **or** the weighted blend of the signals reaches 0.65. Strong
   negative emotion never flags on its own; it is returned as `heavy_emotion`. Each flag
   comes with human-readable `reasons`. `score` is `max(blend, 0.9 × strongest signal)`.
   Details: `ML-MODELS.md` → "How signals combine", and `backend/scoring.py`.
4. Saves a row into the `analyzed_posts` table. The post text is **not** stored
   (`post_text` is written as an empty string for privacy); only the scores, the emotion
   label and `is_harmful` are. **The fake news score is used in the formula above but is
   NOT saved to this table** — it's recalculated fresh on every request, on purpose
   (see `fn = fake_news.predict(text)  # computed fresh each time, not stored in DB`
   in `main.py`).

**Response:**

```json
{
  "score": 0.72,
  "is_harmful": true,
  "reasons": [
    { "type": "clickbait", "score": 0.81, "label": "Sensational headline style" }
  ],
  "lang": "bn",
  "limited": false,
  "content_type": "post",
  "signals": {
    "toxicity": 0.03,
    "clickbait": 0.81,
    "negative_emotion": 0.0,
    "fake_news": 0.0
  },
  "heavy_emotion": null,
  "toxicity": { "toxic": 0.03, "...": "...", "toxicity_score": 0.03 },
  "clickbait": { "clickbait_score": 0.81 },
  "emotion": {
    "sadness": 0.02,
    "...": "...",
    "dominant_emotion": "neutral",
    "emotion_reliable": false,
    "negative_emotion_score": 0.0
  },
  "sentiment": { "sentiment_label": "neutral", "sentiment_score": 0.0 },
  "fake_news": { "fake_news_score": 0.0, "note": "not_news_like" }
}
```

- `reasons` is empty when nothing is flagged, and also empty for a flag that came from the
  blend alone.
- `limited: true` means the text was Banglish: clickbait and fake news were not used.
- `heavy_emotion` is `{ "emotion": "...", "score": ... }` when negative emotion is strong
  but reliable, otherwise `null`.
- `scoring.py` also computes `suppressed_toxicity` (Banglish "soft" toxicity that is not
  flagged), but `main.py` does **not** include it in the response, so the extension cannot
  show it.

**Required fields:** `user_id` and `session_id` are required — the request fails with
a `400` error if either is missing.

**Note on `fake_news`:** if the post is too short to score reliably (fewer than ~15
words for English), you'll get back `{ "fake_news_score": 0.0, "note": "too_short_for_analysis" }`
instead of a real score — this is expected behavior, not a bug. The same happens with the
note `"not_news_like"` when the text has fewer than two news-reporting cues.

---

## `GET /report/weekly`

**Purpose:** Builds the weekly dashboard report — this is calculated fresh every time
it's called, not read from a saved `weekly_reports` row.

**Request (query parameter):**

```
GET /report/weekly?user_id=abc123
```

**What happens internally:**

- Reads the user's last 7 sessions.
- Reads the user's last 100 analyzed posts.
- Counts how many were harmful.
- Averages the screen time across sessions.
- Averages the clickbait and toxicity scores across posts.
- Finds the most common ("dominant") emotion across posts.
- Reads the last 7 mood entries and compares the newest vs. oldest to decide if
  mood is "improving", "declining", or "neutral".

**Response:**

```json
{
  "total_posts_analyzed": 42,
  "harmful_content_detected": 5,
  "average_screen_time": 34,
  "addiction_risk": 0.12,
  "echo_chamber_score": 0,
  "mood_trend": "improving",
  "sessions_count": 7,
  "avg_clickbait_score": 0.21,
  "avg_toxicity_score": 0.09,
  "dominant_emotion": "joy",
  "emotion_breakdown": { "joy": 20, "sadness": 8, "anger": 3 }
}
```

> Note: `echo_chamber_score` is always `0` — this feature is planned but not built
> yet. Also note this report does not include a fake-news average, since fake_news
> scores are never stored in `analyzed_posts` in the first place.

---

## `GET /sessions`

**Purpose:** Gets a full list of all sessions for a user (used to draw the "Recent
Sessions" list and the screen-time chart on the dashboard).

**Request (query parameter):**

```
GET /sessions?user_id=abc123
```

**Response:**

```json
{
  "sessions": [
    { "id": "...", "start_time": "...", "posts_analyzed": 5, "...": "..." }
  ]
}
```

---

## `POST /sessions/{session_id}/end`

**Purpose:** Called automatically when the user leaves Facebook (using the browser's
`sendBeacon`, which works even if the tab is closing).

**Request (JSON body):**

```json
{
  "screen_time_minutes": 12,
  "posts_analyzed": 8,
  "harmful_posts_count": 1
}
```

**What happens internally:** Updates the matching `sessions` row with `end_time`,
`total_screen_time`, `posts_analyzed`, and `harmful_posts_count`.

**Response:**

```json
{ "status": "ended" }
```

---

## `GET /mood`

**Purpose:** Fetches recent mood entries for a user.

**Request (query parameters):**

```
GET /mood?user_id=abc123&days=7
```

`days` is optional and defaults to `7`.

**Response:**

```json
{ "mood_entries": [{ "id": "...", "mood_score": 72, "date": "2026-08-10" }] }
```

---

## `POST /mood`

**Purpose:** Saves a new mood entry (the user manually logs how they feel).

**Request (JSON body):**

```json
{
  "user_id": "abc123",
  "mood_score": 72,
  "content_exposure": "saw a lot of political posts today"
}
```

**Validation:** `mood_score` must be a number between 0 and 100, or the request fails
with a `400` error.

**Response:**

```json
{ "status": "saved" }
```

---

## `GET /settings`

**Purpose:** Fetches a user's app settings. If the user has no settings yet, this
endpoint automatically creates default settings for them.

**Request (query parameter):**

```
GET /settings?user_id=abc123
```

**Default settings** (used if none exist yet):

```json
{
  "auto_analyze": true,
  "show_badges": true,
  "min_confidence": 0.5,
  "detox_mode": false
}
```

---

## `PUT /settings`

**Purpose:** Updates a user's settings. If no settings row exists yet, one is created.

**Request (JSON body):**

```json
{
  "user_id": "abc123",
  "show_badges": false,
  "min_confidence": 0.7
}
```

(Send only the fields you want to change, plus `user_id`.)

**Response:**

```json
{ "status": "updated" }
```

---

## Endpoints mentioned elsewhere but NOT implemented in the backend

The extension's `config.js` file lists a few endpoint paths that **do not exist** in
`main.py`. This is still true and unchanged — it's not a bug that breaks the app
(they are simply never called by the current code), but it's worth knowing about if
you extend the project:

| Listed in `config.js` | Exists in `main.py`?                                             |
| --------------------- | ---------------------------------------------------------------- |
| `/analyze/emotion`    | ❌ No — emotion is only returned as part of `/analyze/clickbait` |
| `/analyze/sentiment`  | ❌ No — same as above, part of `/analyze/clickbait`              |
| `/analyze/full`       | ❌ No — `/analyze/clickbait` already does the full analysis      |
| `/sessions/end`       | ❌ No — the real path is `/sessions/{session_id}/end`            |

See `TROUBLESHOOTING.md` for more about this mismatch.

---

## Coming later: scam detection

Scam detection is only a plan (see `ML-MODELS.md`). There is no scam code in the backend
and no `scam` field in any response. This doc will be updated if it is ever added.
