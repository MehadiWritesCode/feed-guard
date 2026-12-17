# Limitations (honest list)

This file lists what FeedGuard **cannot** do, where it is **weak**, and what is **not finished**.
Every point was checked against the code in this repository (`backend/`, `extensions/`,
`frontend/`) and the saved evaluation files in `Z_DOCS/figures/`. Where a point is a guess or
could not be checked, it says so.

Companion file: [`output.md`](./output.md) (the actual numbers and what the app returns).

> **Short version.** FeedGuard is a university ML project. It works end to end (extension →
> backend → database → dashboard), but its models were tested on **public datasets, never on a
> labelled Facebook feed**, so its real-world accuracy is **unknown and almost certainly lower**
> than the test-set numbers. It is a warning helper, not a judge of truth, and not a medical tool.

---

## 1. What the extension can and cannot see

| Thing on Facebook                          | Analyzed? | Why |
| ------------------------------------------ | --------- | --- |
| Post text (English / Bangla / Banglish)    | Yes       | `content.js` reads the text that is on the page |
| Comment text                               | Yes (toxicity + emotion only) | comments are judged without clickbait / fake news |
| **Images** (photos, memes, quote cards, screenshots of news) | **No** | The extension never reads or downloads images. It asks for no image access, has no OCR and does not use alt-text. A post whose message is only inside a picture is skipped and shows as "too short" |
| Video, Reels, Stories, Live                | No        | Only text on the page is read. No audio, no captions, no frames |
| Private messages, Messenger                | Not designed for | The script runs on every `www.facebook.com` / `m.facebook.com` page (including `/messages`) but only looks for post/comment units. Chat bubbles are probably not picked up (not tested) |
| Text hidden behind "See more"              | Partly    | Only the part Facebook has already put on the page is read |
| Long posts                                 | First 1,000 characters only | `content.js` cuts the text before sending it |
| Posts shorter than 20 characters, comments shorter than 6 | No | skipped as "too short" (`MIN_LEN` in `content.js`) |
| Languages other than English / Bangla / Banglish (Hindi, Arabic, Urdu ...) | Not really | they fall into the English path, and the English models do not understand them |

**It depends on Facebook's page layout.** The script finds posts with selectors such as
`[role="article"]`, `data-ad-preview="message"` and `aria-label="Comment by ..."`. Facebook
changes its HTML often. When it does, FeedGuard can silently find nothing. The panel then prints
"NOTHING found on this page", but nothing repairs it automatically. FeedGuard does not use any
official Facebook API.

---

## 2. Model limits (per signal)

### 2.1 General

- **Training data is public data, not Facebook.** Real posts are longer, code-mixed, sarcastic
  and full of memes. Treat every test-set number as a best case.
- **No real-feed evaluation exists.** Nobody has hand-labelled a sample of real Facebook posts
  and measured FeedGuard on it. The only "live" checks are a few screenshots and manual tries.
- **Classical models, no context.** TF-IDF + Logistic Regression / Random Forest / MLP count
  words and character pieces. They do not understand sarcasm, jokes, quotes, negation, or who is
  speaking. A post that *quotes* abuse to criticise it can be scored as abusive.
- **Probabilities are not calibrated for a real feed.** A "0.80" is a model score on that
  dataset, not an 80% chance of being right.
- **Recall at the deployed thresholds is lower than at 0.50.** The app flags only when a score
  is high, so it misses many true cases (see the table in `output.md`; for example Bangla
  clickbait finds only about 31% of clickbait at the deployed 0.80).

### 2.2 Toxicity

| Path | Model | Honest limits |
| ---- | ----- | ------------- |
| English | `unitary/toxic-bert` (pretrained, not trained or tested by this project) | There is **no evaluation of it in this repo**. It is trained on Jigsaw-style comments, so it can be wrong on Bangladeshi English, slang and reclaimed words. Needs internet the first time (download), and is the slowest model on CPU |
| Bangla | Logistic Regression, hate / not hate | 90.4% accuracy on its test set, but it **over-scores the word `বাচ্চা`** (83% of its training rows containing it are labelled hate) and the dataset has obvious insults labelled "not hate". Binary only: no toxic types |
| Banglish | Logistic Regression + a separate "types" model | Test set is **50% toxic by construction**, so precision on a real feed (maybe a few percent toxic) will be much lower. Type predictions are weak for Troll (F1 0.41), Loathe (0.49), Insult (0.55). The app therefore ignores "soft" types (Troll, Political-Chaos) by default |

Other toxicity limits:

- Toxicity is a **word-level** judgement. Political criticism and heated debate can score high.
  The Banglish "soft types" rule helps only for Banglish.
- For Banglish text the app takes the **maximum** of the Banglish model and `toxic-bert`
  (`toxicity.py`), which raises recall but also raises false alarms on English words.

### 2.3 Clickbait

- **English:** trained on news **headlines**. It over-scores short casual posts (a live test of
  "He is awesome. You should see him." gave about 80%). In the README sidebar screenshot,
  two ordinary English posts show clickbait 35%.
- **Bangla:** the labels mean "tabloid / sensational style", not the strict meaning (a headline
  that hides the key fact). The label also depends strongly on the **website** (7% to 66%
  clickbait by site). The test set uses only unseen sites, so 82.8% accuracy / macro-F1 0.79 is
  honest but modest, and **precision on clickbait is only 0.69 at 0.50**.
- **Banglish: not supported.** The backend still runs the English model on Banglish text, then
  `scoring.py` throws the result away. That meaningless number is still **saved in the database**
  (`clickbait_score`) and is used in the dashboard average (see 6.4).
- Clickbait is meant for headlines. It is run on comments by the backend too (stored in the
  database) but never used to flag a comment.

### 2.4 Emotion

- No "neutral" class is trained. "Neutral" comes only from a **reliability gate**
  (top probability ≥ 0.35, ≥ 0.40 for Banglish, and a margin of 0.10 over the second class).
  These gate values are starting guesses, never tuned on real posts.
- **Bangla emotion is weak:** accuracy 0.629, macro-F1 0.516. `fear` (F1 0.28, only 46 test rows)
  and `surprise` (0.31) are close to unusable. Labels are noisy, and the source dataset's
  `Anger`/`Sadness` columns were swapped (fixed by a label file, see `DATA-PIPELINE.md`).
- **Banglish emotion:** accuracy 0.593, macro-F1 0.590; `anger` is the weakest (F1 0.47).
- **English emotion** (89% accuracy) comes from tweets. Its number is from the training script
  only; `generate_reports.py` does not rebuild its metrics (only three old graphs exist).
- **Known wrong output in the README screenshot:** a Bangla post about Newton's third law was
  shown as `heavy: sadness` (negative emotion 83%). The model reacts to words, not meaning.
- Emotion alone **never flags** a post. It only adds a "heavy emotion" note.
- **Sentiment is not a model.** It is computed from the emotion result, so it inherits all of
  the emotion errors above.

### 2.5 Fake news

- It measures **writing style**, not truth. It cannot check a claim, a photo, a date or a source.
  The UI text says so ("model estimate, not a fact-check").
- It runs only on **news-like text**: at least 15 words **and** at least two news cues
  (words such as `পুলিশ`, `জানিয়েছেন`, `said`, `police`). Status updates, memes and opinion
  posts get `0.0`, which means "not scored", **not** "true".
- **English** model: WELFake, a 2016-era US-politics dataset. Weak transfer to Bangladeshi
  news. Even after removing the "(Reuters)" shortcut, style words such as weekday names still
  lean "real" and "video"/"breaking" still lean "fake".
- **Bangla** model: 15% of its data is fake, so accuracy (0.960) looks better than it is.
  Use the fake-class F1 (0.861) instead. Which source labels count as "fake" was a manual
  decision (`--fake-labels-bn`, default `0,1,2`).
- A tuned threshold (0.787) is saved for Bangla but **not used** by `fake_news.py`.
- **Banglish: not supported.**

### 2.6 Language detection

`detect_lang()` is a rule: any Bangla letter → `bn`; otherwise it counts romanized-Bangla marker
words from a fixed list. So:

- Banglish with spelling not in the list, or only one short sentence, is detected as English.
- English text that contains Bangla names can be mis-routed (the code tries to avoid this).
- Mixed Bangla + English is routed by script share, and can reach the "wrong" model.

---

## 3. Flagging rules (`scoring.py`)

- Thresholds are **hand-picked**: toxicity 0.70 (Banglish 0.80), clickbait 0.80, fake news 0.80,
  blend 0.65. They were not tuned on real posts.
- The blend can still flag a post from several medium scores. This was made safer by raising
  `BLEND_THRESHOLD` from 0.45 to 0.65, but a flag with **no reason** still means "blend only".
- Banglish and comments need one clearly strong signal; they never flag from the blend.
- The report in `Z_DOCS/figures/` shows the Banglish toxicity "deployed" row at **0.70**, but
  `scoring.py` uses **0.80**. The two should be made equal and the report regenerated.
- Strong negative emotion is only a note. A genuinely distressing but non-toxic post (violence
  news, grief) is **not** flagged, by design.

---

## 4. Privacy and security

What is good:

- The post text is **not stored**. `main.py` writes `post_text = ""`. Only the scores, the
  emotion label and `is_harmful` are saved.
- The in-page panel list lives only in the tab's memory.

What is weak (matters if this is ever deployed publicly):

- **No authentication on the backend.** `user_id` is taken from the request body or query
  string and trusted. Anyone who knows a user's UUID can read their sessions, weekly report,
  mood and settings, or write to them. `PyJWT` is in `requirements.txt` and imported in
  `main.py`, but never used.
- **CORS is open** (`allow_origins=["*"]`).
- **Plain HTTP.** The extension talks to `http://localhost:8000`. That is fine on one computer,
  but post text would travel unencrypted if the backend were moved to a server.
- **Post text leaves the page.** Every analysed post/comment (up to 1,000 characters) is sent
  to the backend. Locally that is your own machine; on a hosted backend it would be a privacy
  problem and would need a clear consent screen.
- The database keys live in `.env` files. Use a key you are allowed to expose to a server
  only, and never commit it.
- The extension requests a `scripting` permission it does not use.

---

## 5. Product features that are not finished

| Feature                         | State |
| ------------------------------- | ----- |
| Google sign-in, sessions, dashboard, warning badge, panel | Working |
| Political bias / echo chamber   | **Not built.** `echo_chamber_score` is always `0`; `analyzed_posts.political_bias` is never filled |
| Scam detection                  | **Not in the code.** Documented only as a plan |
| Mood tracking                   | API works, but there is **no screen to enter a mood**, so the mood chart stays empty unless rows are added by hand |
| User settings (`show_badges`, `min_confidence`, `detox_mode`, `auto_analyze`) | Stored by the API, but the **extension never reads them**, so they change nothing. Detox mode is not implemented |
| `weekly_reports` table          | Exists, but nothing writes to it; the report is computed live |
| Popup numbers                   | The popup reads storage key `stats`, which nothing writes, so it can show 0 while the on-page pill shows real numbers |
| Popup "Settings" button         | Does nothing (no options page) |
| `extensions/config.js`          | Not used by any script; lists endpoints that do not exist |
| Works only on `localhost`       | Ports 8000 and 3000 are hard-coded in the extension, manifest and popup. A hosted version needs code changes |
| Scale / speed                   | No load test or latency measurement exists. The extension sends at most 2 requests at a time; `toxic-bert` on a CPU is the slowest step |

---

## 6. Known code inconsistencies (checked in the code)

1. **`BLEND_THRESHOLD`:** the code uses 0.65. Older docs said 0.45 (now fixed in these docs).
2. **Soft-toxicity note never shows.** `scoring.py` returns `suppressed_toxicity`, but
   `main.py` does not put it in the API response, so the panel's "soft: ..." tag cannot appear.
3. **Session counters disagree.** The extension sends `posts_analyzed` (posts only) but
   `harmful_posts_count` (posts **and** comments). A session can show more flagged than analysed.
4. **Posts and comments share one table.** `analyzed_posts` has no `content_type` column, so the
   weekly report (last 100 rows) mixes posts and comments, and `avg_clickbait_score` includes
   meaningless clickbait values from comments and Banglish text.
5. **"Addiction risk" is not addiction.** It is simply `flagged / analysed`.
6. **"Weekly" report is not date-based.** It takes the last 7 sessions and the last 100 rows.
7. **`toxicity_score` column:** `main.py` inserts it and the weekly report reads it, but
   `frontend/types/database.types.ts` does not list it. Check your Supabase table has it.
8. **Typo:** the file is `backend/models/_init_.py` (one underscore each side). Python still
   imports the folder as a namespace package, but the correct name is `__init__.py`.
9. **Duplicate cache:** results are cached by `length + first 80 characters`, so two different
   posts that start the same and have the same length share one result.
10. **Dashboard "What's In Your Feed" always shows zero.** `/report/weekly` returns
    `avg_toxicity_score`, `avg_clickbait_score` and `dominant_emotion`, but `fetchWeeklyReport()`
    in `frontend/lib/api.ts` rebuilds the object and drops those three fields. The toxicity
    bar, clickbait bar, dominant emotion and the "takeaway" sentence therefore always show
    "0% / nothing / balanced", whatever the data. (Fix: copy the three fields in `api.ts`.)
11. **README screenshots may not match the current scoring.** The terminal screenshot shows a
    clickbait score of 0.84 with `harmful=False`; with today's `scoring.py` that would be flagged.

---

## 7. Evaluation limits

- Test sets were cleaned and de-duplicated, but they are still **public datasets**.
- Different models use different splits and sources, so numbers are not directly comparable.
- The "before cleaning" numbers in the changelog were measured on **different, easier** test
  sets. Do not read them as a real drop or gain.
- Thresholds in `scoring.py` were not chosen by validation on real posts.
- Banglish toxicity numbers at "deployed" threshold assume 50% toxic data; see section 2.2.
- English toxicity (`toxic-bert`) has no project-made evaluation at all.

---

## 8. What would help most (in order)

1. Hand-label 300–500 real Facebook posts/comments (English, Bangla, Banglish) and measure every
   signal on them. Choose thresholds from that, not from guesses.
2. Fix the Bangla hate data (`বাচ্চা` bias, mislabelled insults) and re-label a few hundred Bangla
   clickbait headlines with the strict definition.
3. Add backend authentication (verify the Supabase JWT) before any public deployment.
4. Add a `content_type` column and a `fake_news_score` column; count posts and comments separately.
5. Make the extension read the saved settings, or remove the settings screen.
6. Consider a multilingual transformer (for example a BanglaBERT-style model) if a GPU is available.
