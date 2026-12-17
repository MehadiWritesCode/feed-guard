# Troubleshooting

Common problems, why they happen, and how to fix them.

---

## "Missing SUPABASE_URL or SUPABASE_KEY in .env"

**Cause:** `backend/database.py` checks for these two values on startup and refuses
to run without them.

**Fix:** Create a `.env` file inside `backend/` with your real Supabase project URL
and key. See `SETUP-GUIDE.md` Step 2.

---

## A model silently returns 0.0 for every post, in one language only

**Cause:** Every model wrapper (`toxicity.py`, `clickbait.py`, `emotion.py`,
`fake_news.py`) catches its own loading errors and quietly falls back to a `0.0`
score instead of crashing the server. This is good for uptime, but it means a
missing `.pkl` file for one language doesn't show up as an obvious error while the
app is running — you have to check the terminal log at startup.

**Most common reason this happens:** a `.pkl` file the model needs is not in
`backend/models/`. The files are gitignored (`backend/models/*.pkl`) and are created on
your computer by the `train_*.py` scripts, so a fresh checkout has none until you train.

**Fix:**

1. Look at the terminal output when `python main.py` starts — every model prints
   `✅ ... loaded` or `❌ Failed to load ...`. Find the one that failed.
2. Check `backend/models/` and confirm the exact `.pkl` file(s) that model expects
   are actually there (see the file list at the top of `BACKEND-FILES-EXPLAINED.md`).
3. If missing, run the matching `train_*.py` script (see the table in `SETUP-GUIDE.md`,
   part C).

---

## Extension shows "No authenticated user found" in the console forever

**Cause:** `content.js` needs a user ID saved in `chrome.storage.local` before it
will start a session. This ID only gets saved after you log in on the dashboard
(`localhost:3000`) — `app-injector.js` and `background.js` are the only things that
write it there.

**Fix:** Make sure you have signed in at `http://localhost:3000` in the **same
Chrome browser profile** that has the extension loaded, _before_ checking Facebook.

---

## Dashboard shows a yellow "FeedGuard extension not detected" banner

**Cause:** `waitForFeedGuardData()` in `lib/api.ts` waits 2 seconds for
`window.__feedguard_data__` to appear (set by `app-injector.js`). If the extension
isn't installed, isn't enabled, or hasn't run on this page yet, this data never
appears.

**Fix:**

- Confirm the extension is loaded and enabled at `chrome://extensions/`.
- Confirm `manifest.json`'s `content_scripts` includes `localhost:3000` for
  `app-injector.js` — it does by default.
- This banner is not fatal — the dashboard still loads with whatever data already
  exists in the database, it just won't reflect brand-new browsing until the
  extension connects.

---

## Requests from the extension to the backend fail / CORS errors

**Cause:** The backend must be running at `http://localhost:8000` for both the
extension and the frontend to reach it. If it's not running, or running on a
different port, every `fetch()` call in `content.js` and `lib/api.ts` will fail.

**Fix:** Make sure `python main.py` is running and showing no errors, and that
nothing else on your computer is already using port 8000.

---

## Some endpoints listed in `extensions/config.js` "don't exist"

**Cause:** `config.js` lists `/analyze/emotion`, `/analyze/sentiment`,
`/analyze/full`, and `/sessions/end` — but the real backend (`main.py`) only has
`/analyze/clickbait` (which actually runs all 5 signals at once) and
`/sessions/{session_id}/end` (note the `{session_id}` in the path).

**Why it's not breaking anything today:** `content.js` doesn't actually read from
`config.js` — it hardcodes the correct, real endpoint paths directly. So the app
works fine as-is. This mismatch only matters if you try to build new features using
`config.js` as your reference — use `BACKEND-API.md` instead, which reflects the
real, working endpoints.

---

## Popup shows 0 posts analyzed / 0 harmful, even though the badge on Facebook shows numbers

**Cause:** `popup.js` reads its numbers from a `chrome.storage.local` key called
`"stats"`. But `content.js` actually saves its live counters under two different
key names: `feedguard_posts_analyzed` and `feedguard_harmful_count`. These don't
match, so the popup's saved numbers may stay at 0 even while the live badge count
(handled separately through direct `updateStats` messages) works correctly.

**Fix (if you want to patch this yourself):** Update `content.js` to also write to
a `"stats"` object (`{ postsAnalyzed, harmfulContentCount }`), or update `popup.js`
to read the two separate key names instead.

---

## Clicking "⚙️ Settings" in the popup does nothing

**Cause:** `popup.js` calls `chrome.runtime.openOptionsPage()`, but `manifest.json`
does not define an `options_page` (or `options_ui`), and there is no options page
HTML file included in the project.

**Fix:** Add an `options_page` entry to `manifest.json` pointing to a new HTML file,
or change the button to open a specific URL instead (similar to how the Dashboard
button opens `chrome.tabs.create({ url: "..." })`).

---

## Weekly report numbers look "off" or empty right after signing up

**Cause:** `GET /report/weekly` only looks at the **last 7 sessions** and **last 100
analyzed posts** — if you're a brand-new user with very little browsing history yet,
these numbers will naturally be small or zero. This is expected, not a bug.

---

## Mood chart or screen time chart shows "No data yet"

**Cause:** These charts only render once real data exists:

- `MoodChart` needs entries in the `mood_tracking` table (there is currently no
  built-in UI to log a mood — `saveMoodEntry()` exists in `lib/api.ts`, but no page
  calls it yet, so mood data must currently be added manually, for example via the
  Supabase Table Editor, or by building a small mood-logging form).
- `ScreenTimeChart` needs at least one **ended** session (a session becomes "ended"
  after you leave Facebook and `sendBeacon` successfully reaches
  `/sessions/{id}/end`).

---

## Toxicity model takes a long time to respond on the very first request

**Cause:** `models/toxicity.py` loads the `unitary/toxic-bert` model lazily on
import. The very first time the backend starts (or the very first time it's used
after starting), HuggingFace may need to download the model files from the
internet, which can take 10–30 seconds. Every request after that is fast, since the
model stays loaded in memory. This only applies to the **English** toxicity model —
the Bangla toxicity model loads instantly from its local `.pkl` file.

**Fix:** Just wait for the first request/startup to finish. If you have no internet
connection at all on first run, the model will fail to load, and `toxicity.py` will
safely fall back to returning `0.0` for every score instead of crashing — you'll see
a `❌ Failed to load toxic-bert` message in the terminal.

---

## Backend crashes or behaves oddly for Bangla toxicity when run from an unusual working directory

**Cause:** Unlike `clickbait.py`, `emotion.py`, and `fake_news.py` (which all build
an absolute path to their `.pkl` files using
`os.path.join(os.path.dirname(__file__), ...)`), `toxicity.py` loads its Bangla
files using a hardcoded relative path (`"models/toxicity_model_bn.pkl"`). This only
resolves correctly if the server process was started from inside the `backend/`
folder.

**Fix:** Always run `python main.py` from inside `backend/` (as the setup guide
already tells you to). If you need to run it from elsewhere (e.g. a process
manager, a different working directory), update `toxicity.py` to use the same
`os.path.dirname(__file__)` pattern as the other model files.

---

## `ModuleNotFoundError: No module named 'matplotlib'` (or `openpyxl`)

**Cause:** `scripts/generate_reports.py` draws graphs with `matplotlib`, and the Banglish scripts
read `.xlsx` files with `openpyxl`. Neither is needed to run the backend, so they are not
in `requirements.txt`.

**Fix:** `pip install matplotlib openpyxl`.

---

## `ArrowInvalid: Invalid regular expression: invalid escape sequence: \u`

**Cause:** newer versions of pandas keep text in an Arrow-backed format whose regex engine
does not understand `\u0980-\u09FF` ranges. Any `df["col"].str.contains(...)` /
`.str.replace(..., regex=True)` using a Bangla range fails.

**Fix:** the current `prepare_all.py` runs these checks with Python's
own `re` (via `.map`). If you write new code that touches Bangla ranges, do the same.

---

## Emotion labels look swapped (anger shown for sadness, or similar)

**Cause:** the label file `models/emotion_labels_bn.pkl` must list names in exactly the
same order as the model's `classes_`; the app pairs the two. Also, the Bangla emotion
dataset's `Anger` and `Sadness` column names are swapped (see `DATA-PIPELINE.md` →
"Anger / Sadness swap").

**Check:**

```bash
python -c "import joblib; m=joblib.load('models/emotion_model_bn.pkl'); print(list(m.classes_)); print(joblib.load('models/emotion_labels_bn.pkl'))"
```

Then test "মন খুব খারাপ" (should be sadness) and an abusive sentence (should be anger).
Do **not** relabel by hand after a retrain that already used the swap fix: it would flip
them back.

---

## Fake news is always `0.0` with a note `not_news_like` or `too_short_for_analysis`

**Cause:** this is intentional. The score is only computed for texts with at least 15
words and at least two news-reporting cues (`পুলিশ`, `জানিয়েছেন`, `অভিযোগ`, `said`, ...). Status
updates, memes and essays are skipped.

**Fix / test:** use a real news paragraph, or set the environment variable
`FAKE_NEWS_MIN_CUES=0` to switch the cue check off (not recommended for real use).

---

## A harmless post was flagged and the warning shows no reason

**Cause:** no single signal reached its threshold; the flag came from the weighted blend
(`BLEND_THRESHOLD = 0.65` in `backend/scoring.py`). Several mid-level scores can still add up.

**Fix:** raise `BLEND_THRESHOLD` a little more (for example 0.70) and test on posts you
labelled yourself. Every flag from a single strong signal does show a reason.

---

## The panel says "1 too short" for a post that clearly has content

**Cause:** the post's text is inside an **image** (quote card, news card). The extension
reads page text only, so there is nothing to analyze.

---

## After retraining, Bangla results look strange

**Cause (usual):** the `.pkl` files and the text cleaner no longer match. The cleaner
(`models/bn_text_utils.py`) and the tokenizer settings are baked into how the models were
trained.

**Fix:** retrain **all four** Bangla models together (fake news, clickbait, emotion, hate)
after any change to `bn_text_utils.py`. To go back to the previous models, restore the
matching `.pkl` files, their `emotion_labels_bn.pkl`, and the old `bn_text_utils.py` and
`fake_news.py` from the `backup_old/` copy you made before training
(`TRAINING-GUIDE.md`, step 1).

---

## `generate_reports.py` prints `SKIP`, `AUC < 0.5` or `ERROR`

- `SKIP: ... test` or `SKIP: models/...` → run `prepare_all.py` first, or the model file is
  missing (train it).
- `AUC < 0.5` → the labels are inverted somewhere. Check the label conventions in
  `DATA-PIPELINE.md`.
- Banglish models: if you retrained them with the current code, add
  `--banglish-normalizer current`.

---

## The panel says "NOTHING found on this page"

**Cause:** Facebook changed its page structure and the selectors in `content.js`
(`[role="article"]`, `data-ad-preview="message"`, ...) no longer match.

**Fix:** inspect a post in DevTools and update `collectCandidates()` / `extractContent()`
in `extensions/content.js`. There is no automatic repair.

---

## Posts with only a picture are never analyzed

**Cause:** by design. The extension reads page text only; it does not access images, video
or audio, and there is no OCR. See `analysis/limitation.md`.

---

## `git status` lists `.env` or `.pkl` files

**Cause:** they were committed before `.gitignore` covered them.

**Fix:** `git rm --cached <file>` (the file stays on disk), commit, and **rotate any key
that was in a committed `.env`**: older commits still hold it.

---

## General debugging tips

- **Backend:** watch the terminal running `python main.py` — every endpoint prints
  clear `✅` (success) or `❌` (error) log lines, and every model prints whether it
  loaded successfully for each language at startup.
- **Extension:** open Chrome DevTools on the Facebook tab (`F12` → Console) — every
  step of `content.js` logs what it's doing with emoji markers (`🛡️`, `👀`, `📍`,
  `✅`, `❌`).
- **Frontend:** open Chrome DevTools on the dashboard tab — `app/dashboard/page.tsx`
  and `lib/api.ts` also log each fetch call and its result.
