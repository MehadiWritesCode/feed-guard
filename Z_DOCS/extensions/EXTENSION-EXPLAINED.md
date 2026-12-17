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
| `permissions: ["storage", "scripting", "notifications"]` | Extension can save data locally and show desktop notifications. (`scripting` is requested but no code uses it.) No image or tab-reading permission is requested |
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
> `/sessions/end`) don't exist in the real backend (see `BACKEND-API.md`). This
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

**Purpose:** The most important file. It runs inside the Facebook page, finds posts and
comments, sends their text to the backend, and shows the result on the page.

> **What gets analyzed:** only the **text** the page exposes. The extension does **not**
> read images, video or audio (it asks for no image access, has no OCR and does not use
> alt-text). A post needs at least **20** characters and a comment at least **6**
> (`MIN_LEN`); shorter or empty items are counted as "too short". Only the first **1,000**
> characters are sent. At most 2 requests are in flight at once (`MAX_CONCURRENT`).

**What it does, in order:**

1. **Login check.** `initialize()` looks for a saved user ID in `chrome.storage.local`. If
   it is there, it starts a session. If not, `startAuthPolling()` checks every 3 seconds.
   A storage listener reacts to login, logout and a changed user.
2. **`startSession()`** calls `POST /sessions/start`, keeps the `session_id`, and resets
   the counters. If the backend is down, the on-page panel shows "Backend unreachable".
3. **Finding items.** A `MutationObserver`, a scroll listener and a 5-second timer all call
   `scheduleScan()`, which waits until the page has been quiet for 800 ms.
   `collectCandidates()` gathers `[role="article"]` elements, message containers
   (`data-ad-preview="message"`) and feed wrappers.
4. **Post or comment?** `getContentType()` uses the element's `aria-label` ("Comment by
   ...") or the presence of its own "Reply" button.
5. **Getting clean text.** `extractContent()` takes Facebook's message container if there
   is one, otherwise the leaf text blocks (`dir="auto"`), otherwise the element's whole
   text. It removes UI words ("Like", "Reply", times, counts), the hidden
   "Facebook Facebook ..." filler and the "… See more" tail, and drops repeated-word junk.
6. **Waiting until the text is stable.** An item is sent only if it is near the screen and
   its text was the same on **two consecutive scans** (so half-loaded posts are not analysed).
7. **Sending.** `enqueueAnalysis()` puts it in a queue; `runJob()` calls
   `POST /analyze/clickbait` with `text`, `content_type`, `user_id`, `session_id`.
   Results are cached by `type + length + first 80 characters`.
8. **Showing the result** (`handleResult()`): it always records a row in the panel. If
   `is_harmful` is true it also adds a red banner with the reasons (`addWarningBadge`), a red
   outline (`highlightFlagged`), a toast with a "Show me" button (`showToast`), updates the
   toolbar badge, and (at most every 30 seconds) asks `background.js` for a desktop
   notification.
9. **On-page UI.** A Shadow-DOM pill at the bottom-left (`🛡️ FeedGuard · N analyzed · M
   flagged`) opens a panel with status, scan counts and the last 50 items with four score
   chips each. It uses `textContent` only, because page text is untrusted. The list lives in
   memory only.
10. **On page unload** it sends the session end stats with `navigator.sendBeacon` to
    `POST /sessions/{id}/end`.

> **Counter detail:** `posts_analyzed` counts **posts only**, while `harmful_posts_count`
> counts flagged **posts and comments**. A session can therefore show more flagged than
> analysed.

> **Fragile by nature:** all the selectors depend on Facebook's current HTML. If Facebook
> changes it, the panel will say "NOTHING found on this page" (see `TROUBLESHOOTING.md`).

---

### What the extension does and does not analyze

- Analyzed: post text and comment text in English, Bangla and Banglish (the backend picks the
  language path).
- Comments are sent with `content_type: "comment"`, so the backend judges them on toxicity
  and emotion only (see `BACKEND-API.md`).
- Not analyzed: images (including text inside images), video, Reels, Stories, audio.
  A picture-only post lands in "too short". This is a deliberate limit, not a bug.
- Not read: the saved user settings (`show_badges`, `min_confidence`, `detox_mode`). The
  extension never calls `GET /settings`.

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
