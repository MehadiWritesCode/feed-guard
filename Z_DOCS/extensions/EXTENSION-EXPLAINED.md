# Chrome Extension Explained

This doc walks through **every file** inside `/extensions`, one by one, in simple
English. This is the Chrome extension — the part that actually runs on facebook.com.

```
extensions/
├── manifest.json
├── config.js
├── background.js
├── content.js
├── app-injector.js
├── images/
│   ├── icon16.png
│   ├── icon48.png
│   └── icon128.png
└── popup/
    ├── popup.html
    ├── popup.css
    └── popup.js
```

---

## `manifest.json`

**Purpose:** The "settings file" every Chrome extension must have. It tells Chrome
what the extension is called, what permissions it needs, and which script runs where.

**Key parts explained:**

| Setting                                                  | What it means                                                                                                                               |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `manifest_version: 3`                                    | Uses Manifest V3, the current Chrome extension standard                                                                                     |
| `permissions: ["storage", "scripting", "notifications"]` | Extension can save data locally, run scripts, and show desktop notifications                                                                |
| `host_permissions`                                       | The extension is allowed to talk to `facebook.com`, `m.facebook.com`, `localhost:8000` (backend), and `localhost:3000` (dashboard)          |
| `content_scripts`                                        | Defines which JS file auto-runs on which website: `app-injector.js` runs on the dashboard (`localhost:3000`), `content.js` runs on Facebook |
| `background: service_worker`                             | `background.js` runs in the background the whole time the browser is open                                                                   |
| `action.default_popup`                                   | Clicking the extension icon opens `popup/popup.html`                                                                                        |

---

## `config.js`

**Purpose:** A small config file meant to centralize settings like the backend URL
and default preferences, so they aren't hardcoded in multiple files.

**What it contains:**

- `API_BASE_URL` — `http://localhost:8000`
- `ENDPOINTS` — a list of API paths the extension might call
- `SETTINGS` — default values for `auto_analyze`, `show_badges`, `min_confidence`,
  `detox_mode`

> ⚠️ **Note:** This file is **not actually imported or used** by `content.js` right
> now — `content.js` hardcodes its own `API_BASE_URL` and its own endpoint path
> (`/analyze/clickbait`) directly, instead of reading from `config.js`. Also, some
> endpoints listed here (`/analyze/emotion`, `/analyze/sentiment`, `/analyze/full`,
> `/sessions/end`) don't exist in the real backend (see `03-BACKEND-API.md`). This
> file looks like planning/scaffolding for a more centralized setup that wasn't
> finished yet — it doesn't break anything, it's just currently unused.

---

## `background.js`

**Purpose:** The extension's "service worker" — a script that runs in the background
the whole time Chrome is open, even when you're not on Facebook. It listens for
messages from `content.js` and `app-injector.js` and reacts to them.

**What it listens for (`chrome.runtime.onMessage`):**

| Message `action`         | What it does                                                                                                                 |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| `updateStats`            | Updates the small number badge on the extension's toolbar icon, and colors it red if harmful content was found, green if not |
| `harmfulContentDetected` | Shows a Chrome desktop notification with the reason a post was flagged                                                       |
| `setAuthUserId`          | Saves the logged-in user's ID into `chrome.storage.local` so `content.js` can use it later                                   |
| `clearAuthUserId`        | Removes the saved user ID and session ID (used on logout)                                                                    |

This is the "glue" that lets the dashboard website (through `app-injector.js`) tell
the Facebook content script (`content.js`) who the logged-in user is, and lets
`content.js` update the visible extension icon.

---

## `content.js`

> **What gets analyzed:** only the text the page exposes. A post needs at least **20** characters and a
> comment at least **6** (`MIN_LEN` in `content.js`); shorter items count as "too short". Text that is
> drawn **inside an image** (quote cards, news cards with no caption) is not readable, so such posts are
> skipped. At most 2 requests are in flight at once (`MAX_CONCURRENT`).

**Purpose:** The most important file — this is the script that actually runs inside
the Facebook page and does the real work.

**What it does, in order:**

1. **On load**, checks `chrome.storage.local` for a saved user ID.
   - If found, immediately starts a new session (`startSession()`).
   - If not found, starts polling storage every 3 seconds until a user logs in
     (`startAuthPolling()`).

2. **Listens for login/logout** — if the saved user ID changes (or is removed), it
   reacts immediately by starting a new session or pausing tracking.

3. **`startSession()`** — calls `POST /sessions/start` and saves the returned
   `session_id` for later use. It also resets the post counters.

4. **Watches the page for new posts** using a `MutationObserver` (a browser API that
   fires a callback whenever the page's HTML changes) plus a scroll listener and a
   3-second backup timer — Facebook loads content dynamically as you scroll, so
   multiple detection methods are used together to not miss posts.

5. **`extractPostText(article)`** — tries several CSS selectors to find the real text
   of a post inside Facebook's complex, ever-changing HTML structure. If no specific
   selector works, it falls back to collecting all text on the post and picking the
   longest chunk, filtering out button labels like "Like", "Comment", "Share".

6. **`getTextFingerprint(text)`** — creates a simple "fingerprint" (length + first 80
   characters) for each post's text, so the same post isn't analyzed twice if you
   scroll past it again.

7. **`analyzePost(postElement)`** — sends the post's text (max 500 characters) to
   `POST /analyze/clickbait` along with the user ID and session ID. If the response
   says `is_harmful: true`, it:
   - calls `addWarningBadge()` to draw a red badge on the post
   - sends a message to `background.js` to update the toolbar badge
   - sends a message to `background.js` to trigger a desktop notification
   - saves updated counters into `chrome.storage.local`

8. **`addWarningBadge(postElement, data)`** — inserts a styled red `<div>` at the top
   of the post with the message "🚨 Harmful Content Detected (XX% confidence)". Uses
   `!important` CSS so Facebook's own styles can't override it. It also marks the
   post with `dataset.badgeAdded = "true"` so a second badge is never added to the
   same post.

9. **On page unload** (`beforeunload` event) — sends final session stats to
   `POST /sessions/{id}/end` using `navigator.sendBeacon`, which is a special browser
   API designed to reliably deliver small amounts of data even as the page is closing
   (a normal `fetch()` call might get cancelled mid-request when the tab closes).

---

### What the extension does and does not analyze

- A post is analyzed only if its text is at least **20 characters**; a comment only if it
  is at least **6 characters** (`MIN_LEN` in `content.js`). Shorter items are counted as
  "too short" in the panel.
- The extension reads the **page text** only. A post whose words are inside an image (quote
  cards, news cards without a caption) has no text to send, so it also lands in "too
  short". Reading text out of images (Facebook's image alt-text, or OCR) is not built yet.
- Comments are sent with `content_type: "comment"`, so the backend judges them on toxicity
  and emotion only (see `BACKEND-API.md`).

---

## `app-injector.js`

**Purpose:** A small "bridge" script that runs on the **dashboard website**
(`localhost:3000`), not on Facebook. It moves the logged-in user's ID from the
website into the extension's storage.

**Why this is needed:** The dashboard uses Supabase's cookie-based login (safer, but
the session info isn't stored in a place the extension's content script can read
directly). So instead, the dashboard page sends the user ID using
`window.postMessage`, and this script listens for it.

**What it does:**

1. Sends a message asking the dashboard page "please tell me who is logged in"
   (`REQUEST_AUTH_USER_ID`).
2. Listens for the dashboard's reply (`AUTH_USER_ID` message) and forwards that user
   ID to `background.js` using `chrome.runtime.sendMessage`.
3. Also reads any already-saved session stats from `chrome.storage.local` and
   attaches them to `window.__feedguard_data__`, so the dashboard's own React code
   (see `lib/api.ts` in the frontend) can check "is the FeedGuard extension actually
   installed and active?"

---

## `images/` folder

Just the extension's icon in 3 sizes (16px, 48px, 128px), used in the browser
toolbar, extensions page, and popup.

---

## `popup/popup.html`, `popup/popup.css`, `popup/popup.js`

**Purpose:** This is the small window that appears when you click the FeedGuard icon
in Chrome's toolbar.

**`popup.html`** — the structure: a header, a stats section (posts analyzed / harmful
content count), two buttons (Dashboard, Settings), and a status line.

**`popup.css`** — dark theme styling (black background, white text), sized to a
fixed 320px width popup window.

**`popup.js`** — 3 jobs:

1. On open, reads saved stats from `chrome.storage.local` (under the key `"stats"`)
   and fills in the numbers.
2. "📊 Dashboard" button → opens `http://localhost:3000/dashboard` in a new tab.
3. "⚙️ Settings" button → opens the extension's options page (`chrome.runtime.openOptionsPage()`).
4. Also listens for live `updateStats` messages so the numbers update in real time if
   the popup is open while you're browsing Facebook.

> 💡 Note: `popup.js` reads stats from a `chrome.storage.local` key named `"stats"`,
> but `content.js` actually saves stats under two separate keys:
> `feedguard_posts_analyzed` and `feedguard_harmful_count` (see step 7 above). This
> means the popup's saved numbers may not update from `content.js`'s writes unless
> something else also writes to the `"stats"` key. It's a small mismatch worth fixing
> if you want the popup's saved numbers to always match what's shown live.

> 💡 Also note: `popup.js` calls `chrome.runtime.openOptionsPage()`, but there is no
> `options_page` defined in `manifest.json` and no options page file in this project
> — clicking "Settings" currently won't open anything until an options page is added.
