// extensions/content.js
// FeedGuard Chrome Extension - Content Script for Facebook Feed Analysis

console.log("🛡️ FeedGuard Content Script Loading...");

const API_BASE_URL = "http://localhost:8000";

// Global state variables
let currentUserId = null;
let currentSessionId = null;
let postsAnalyzed = 0;
let harmfulCount = 0;
let commentsAnalyzed = 0;
let sessionStartTime = Date.now();
let sessionStarting = false;

const AUTH_POLL_INTERVAL_MS = 3000;
let authPollTimer = null;

// Initialize script: check if user is authenticated
async function initialize() {
  try {
    chrome.storage.local.get(["feedguard_user_id"], (result) => {
      if (result.feedguard_user_id) {
        currentUserId = result.feedguard_user_id;
        console.log("✅ Using real Supabase auth UUID:", currentUserId);
        startSession();
      } else {
        console.warn(
          "❌ No authenticated user found. Please log in at http://localhost:3000",
        );
        startAuthPolling();
      }
    });
  } catch (error) {
    console.error("❌ Initialization error:", error);
  }
}

// Poll storage for auth UUID when user logs in
function startAuthPolling() {
  if (authPollTimer) return;

  authPollTimer = setInterval(() => {
    chrome.storage.local.get(["feedguard_user_id"], (result) => {
      if (result.feedguard_user_id) {
        currentUserId = result.feedguard_user_id;
        console.log("✅ Auth UUID became available:", currentUserId);
        clearInterval(authPollTimer);
        authPollTimer = null;
        startSession();
      }
    });
  }, AUTH_POLL_INTERVAL_MS);
}

// Listen for auth changes in storage (login/logout)
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local") return;

  if (changes.feedguard_user_id) {
    const newUserId = changes.feedguard_user_id.newValue;

    if (!newUserId) {
      console.warn("⚠️ User logged out — pausing session tracking");
      currentUserId = null;
      currentSessionId = null;
      startAuthPolling();
      return;
    }

    if (newUserId !== currentUserId) {
      console.log("🔄 Auth UUID changed, restarting session:", newUserId);
      currentUserId = newUserId;
      startSession();
    }
  }
});

// Start a new browsing session in the backend
async function startSession() {
  if (!currentUserId) {
    console.error("❌ Cannot start session: no authenticated user ID");
    return;
  }

  if (sessionStarting) {
    console.log(
      "ℹ️ Session start already in progress, skipping duplicate call",
    );
    return;
  }
  sessionStarting = true;

  try {
    const response = await fetch(
      `${API_BASE_URL}/sessions/start?user_id=${encodeURIComponent(currentUserId)}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      },
    );

    if (!response.ok) {
      console.error("❌ Session start failed with status:", response.status);
      uiState.backendError = `Session start failed (HTTP ${response.status}) — check the backend log`;
      renderUI();
      return;
    }

    const data = await response.json();
    currentSessionId = data.session_id;
    sessionStartTime = Date.now();
    postsAnalyzed = 0; // Reset counters for new session
    commentsAnalyzed = 0;
    harmfulCount = 0;
    uiState.backendError = null;

    console.log("✅ Session started:", currentSessionId);

    chrome.storage.local.set({
      feedguard_session_id: currentSessionId,
      feedguard_session_start: sessionStartTime,
    });
  } catch (error) {
    console.error("❌ Session start error:", error);
    uiState.backendError =
      "Backend unreachable — is uvicorn running on localhost:8000?";
    renderUI();
  } finally {
    sessionStarting = false;
  }
}

// Debounced observer: Facebook mutates the DOM constantly while a post is still
// rendering. Scanning on every mutation analysed half-loaded text. Wait until
// mutations settle for 800ms.
const observer = new MutationObserver(() => scheduleScan());
let scanTimer = null;
function scheduleScan() {
  clearTimeout(scanTimer);
  scanTimer = setTimeout(scanExistingPosts, 800);
}

// Create a fingerprint of text to avoid duplicate analysis
function getTextFingerprint(text, type) {
  return `${type}:${text.length}:${text.substring(0, 80)}`;
}

// ---------------- Content type + text extraction ----------------
// Facebook renders BOTH posts and comments as [role="article"]. They must be told
// apart (a comment's "clickbait" score is meaningless) and their text must exclude
// the UI chrome (author name, "1h", "Reply", "See translation", reaction counts).
const MIN_LEN = { post: 20, comment: 6 };

const CHROME_RE = new RegExp(
  "^(·|•|Like|Liked|Reply|Replied|Share|Comment|Edited|See translation|See original|" +
    "Rate this translation|Hide|Top fan|Author|by author|Follow|Write a (reply|comment)…?|" +
    "Most relevant|All comments|View( all)? \\d+ (more )?(replies|reply|comments?)|" +
    "View more comments|See more|\\d+(\\.\\d+)?[KkMm]?|" +
    "\\d+\\s?(s|m|min|mins|h|hr|hrs|d|w|wk|y|yr)|Just now|Yesterday)$",
  "i",
);

// Facebook injects hidden "Facebook Facebook Facebook ..." text to defeat scrapers, and
// truncates long posts with "… See more". Neither is part of what the author wrote.
const NOISE_RES = [
  /(?:\bFacebook\b[\s·]*){3,}/gi,
  /(?:…|\.{3})\s*See more\s*$/i,
];

function stripNoise(t) {
  let s = t;
  for (const re of NOISE_RES) s = s.replace(re, " ");
  return s.replace(/[ \t]+/g, " ").trim();
}

// Repeated-word junk ("foo foo foo foo ...") is not text worth analysing
function isGarbage(text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  return words.length >= 8 && new Set(words).size / words.length < 0.3;
}

function isChromeLine(line) {
  return CHROME_RE.test(line.trim());
}

// Pure function (unit-testable): raw innerText -> clean body text
function cleanLines(raw, type, author) {
  let lines = (raw || "")
    .split(/\n+/)
    .map((l) => stripNoise(l))
    .filter((l) => l && !isChromeLine(l));
  if (type === "comment" && lines.length > 1) {
    const first = lines[0].toLowerCase();
    if (
      (author && first === author.toLowerCase()) ||
      (!author && lines[0].length <= 40)
    ) {
      lines = lines.slice(1); // first line is the commenter's name
    }
  }
  return lines.join(type === "comment" ? " " : "\n").trim();
}

function getContentType(el) {
  const label = (el.getAttribute("aria-label") || "").trim();
  if (/^(comment|reply) (by|to)\b/i.test(label)) return "comment";
  // Fallback: a comment has its OWN "Reply" button (not one belonging to a nested article)
  const btns = el.querySelectorAll('[role="button"]');
  for (const b of btns) {
    if (
      b.innerText &&
      b.innerText.trim() === "Reply" &&
      b.closest('[role="article"]') === el
    ) {
      return "comment";
    }
  }
  return "post";
}

function getAuthorFromLabel(el) {
  const m = (el.getAttribute("aria-label") || "").match(
    /^(?:comment|reply) by (.+?)(?: (?:to .+?)?(?:\d+|a|an|about|just)\b.*)?$/i,
  );
  return m ? m[1].trim() : null;
}

function ownTextNodes(el, selector) {
  // elements matching selector that belong to `el` itself, not to a nested article
  return Array.from(el.querySelectorAll(selector)).filter((n) => {
    const art = n.closest('[role="article"]');
    return (
      (!art || art === el) &&
      !n.closest('[role="button"]') &&
      !n.closest('a[role="link"]')
    );
  });
}

function extractContent(el, type) {
  const author = type === "comment" ? getAuthorFromLabel(el) : null;

  // 1) Posts: Facebook's own message container
  if (type === "post") {
    const msg = el.matches?.(
      '[data-ad-preview="message"], [data-ad-comet-preview="message"]',
    )
      ? el
      : el.querySelector(
          '[data-ad-preview="message"], [data-ad-comet-preview="message"]',
        );
    if (msg) {
      const t = cleanLines(msg.innerText, "post");
      if (t) return t;
    }
  }

  // 2) Leaf text blocks (dir="auto") that belong to this element only
  const blocks = ownTextNodes(el, 'div[dir="auto"], span[dir="auto"]').filter(
    (n) => !n.querySelector('div[dir="auto"], span[dir="auto"]'),
  );
  const parts = blocks
    .map((n) => stripNoise(n.innerText.trim()))
    .filter((t) => t && !isChromeLine(t));
  if (parts.length) {
    const joined = parts.join(type === "comment" ? " " : "\n").trim();
    if (joined) return joined;
  }

  // 3) Fallback: whole innerText with chrome stripped
  return cleanLines(el.innerText, type, author);
}

// ---- Analysis queue: max 2 requests at once, results cached by text ----
const MAX_CONCURRENT = 2;
const analysisQueue = [];
let activeRequests = 0;
const resultCache = new Map(); // fingerprint -> response data
let lastNotificationAt = 0;
const NOTIFY_COOLDOWN_MS = 30000;

function enqueueAnalysis(el, text, fingerprint, type) {
  const preview = text.replace(/\s+/g, " ").substring(0, 50);
  if (resultCache.has(fingerprint)) {
    handleResult(el, resultCache.get(fingerprint), type, preview);
    return;
  }
  analysisQueue.push({ el, text, fingerprint, type, preview });
  pumpQueue();
}

function pumpQueue() {
  while (activeRequests < MAX_CONCURRENT && analysisQueue.length) {
    const job = analysisQueue.shift();
    activeRequests++;
    runJob(job).finally(() => {
      activeRequests--;
      pumpQueue();
    });
  }
}

async function runJob({ el, text, fingerprint, type, preview }) {
  if (!currentSessionId || !currentUserId) return;
  // Element scrolled away / removed while waiting in queue
  if (!document.contains(el)) return;
  try {
    const response = await fetch(`${API_BASE_URL}/analyze/clickbait`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: text.substring(0, 1000),
        content_type: type, // "post" | "comment"
        user_id: currentUserId,
        session_id: currentSessionId,
      }),
    });
    if (!response.ok) {
      console.error("❌ Analysis request failed:", response.status);
      uiState.backendError = `Analysis request failed (HTTP ${response.status}) — check the backend log`;
      renderUI();
      delete el.dataset.feedguardDone; // allow retry
      return;
    }
    const data = await response.json();
    uiState.backendError = null;
    resultCache.set(fingerprint, data);
    if (type === "post") postsAnalyzed++;
    else commentsAnalyzed++;
    handleResult(el, data, type, preview);
  } catch (error) {
    console.error("❌ Analysis error:", error);
    uiState.backendError =
      "Backend unreachable — is uvicorn running on localhost:8000?";
    renderUI();
    delete el.dataset.feedguardDone;
  }
}

const fmt = (v) => (typeof v === "number" ? v.toFixed(2) : "-");

function handleResult(el, data, type, preview) {
  const s = data.signals || {};
  const isComment = type === "comment";
  // Per-signal breakdown so you can see WHAT produced the score.
  // Clickbait / fake-news are not used for comments (meaningless on a one-liner).
  console.log(
    `✅ [${type.toUpperCase()}] harm=${Math.round(data.score * 100)}% | ` +
      `tox=${fmt(s.toxicity)} click=${isComment ? "n/a" : fmt(s.clickbait)} ` +
      `neg=${fmt(s.negative_emotion)} fake=${isComment ? "n/a" : fmt(s.fake_news)} | ` +
      `emotion=${data.emotion?.dominant_emotion} sentiment=${data.sentiment?.sentiment_label} ` +
      `lang=${data.lang} | "${preview}"`,
  );
  chrome.storage.local.set({ feedguard_posts_analyzed: postsAnalyzed });
  recordEvent(el, data, type, preview);

  if (!data.is_harmful) return;

  harmfulCount++;
  addWarningBadge(el, data, type);
  highlightFlagged(el);
  showToast(type, data, el);

  chrome.runtime.sendMessage({
    action: "updateStats",
    postsAnalyzed,
    harmfulContentCount: harmfulCount,
  });
  chrome.storage.local.set({ feedguard_harmful_count: harmfulCount });

  // Throttle desktop notifications — the inline badge already marks every item.
  const now = Date.now();
  if (now - lastNotificationAt > NOTIFY_COOLDOWN_MS) {
    lastNotificationAt = now;
    const top = data.reasons?.[0]?.label || "Harmful content";
    chrome.runtime.sendMessage({
      action: "harmfulContentDetected",
      reason: `${type === "comment" ? "Comment" : "Post"} flagged — ${top}`,
    });
  }
}

// Render a warning badge that explains WHY the post was flagged
function addWarningBadge(postElement, data, type = "post") {
  if (postElement.dataset.badgeAdded) return;

  const badge = document.createElement("div");
  badge.className = "feedguard-warning-badge";

  const pct = Math.round(data.score * 100);
  const title = document.createElement("div");
  title.textContent = `🚨 FeedGuard warning — ${type} (${pct}%)`;
  title.style.fontWeight = "bold";
  badge.appendChild(title);

  if (data.limited) {
    const note = document.createElement("div");
    note.textContent = "ℹ️ Limited analysis (Banglish)";
    note.style.fontStyle = "italic";
    badge.appendChild(note);
  }

  (data.reasons || []).forEach((r) => {
    const line = document.createElement("div");
    line.textContent = `• ${r.label} — ${Math.round(r.score * 100)}%`;
    badge.appendChild(line);
  });

  badge.setAttribute(
    "style",
    `
    background: #d32f2f !important;
    color: white !important;
    padding: 8px 12px !important;
    border-radius: 4px !important;
    font-size: 12px !important;
    margin: 8px 0 !important;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    box-shadow: 0 2px 4px rgba(0,0,0,0.3) !important;
    display: block !important;
    z-index: 9999 !important;
    position: relative !important;
  `,
  );

  postElement.insertBefore(badge, postElement.firstChild);
  postElement.dataset.badgeAdded = "true";
}

// Debounce helper to prevent excessive function calls
function debounce(fn, delay) {
  let timeout;
  return function (...args) {
    clearTimeout(timeout);
    timeout = setTimeout(() => fn.apply(this, args), delay);
  };
}

// Start monitoring DOM for new posts
function startObserver() {
  if (!document.body) {
    console.log("⏳ Waiting for document.body...");
    setTimeout(startObserver, 100);
    return;
  }

  // Watch for DOM changes
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  console.log("👀 Observer started, monitoring for posts...");
  ensureUI();
  setInterval(renderUI, 2000); // keep status (login / backend) fresh

  // Listen for scroll events (Facebook loads posts dynamically)
  window.addEventListener(
    "scroll",
    debounce(() => {
      scheduleScan();
    }, 500),
  );

  // Periodic scan as fallback (MutationObserver might miss some changes)
  setInterval(scheduleScan, 5000);
}

// ================= On-page UI (Shadow DOM, so Facebook's CSS cannot touch it) =================
// A small pill bottom-left shows status + counts; click it for the panel (what was found,
// what was analysed, why something was skipped). Flagged items also pop a toast. This
// replaces having to read the DevTools console.
const uiState = {
  backendError: null, // string | null
  scan: {
    found: 0,
    posts: 0,
    comments: 0,
    offscreen: 0,
    short: 0,
    waiting: 0,
    done: 0,
    queued: 0,
    at: 0,
  },
  events: [], // newest first, max 40
  open: false,
};
let uiRoot = null;

const UI_CSS = `
:host { all: initial; }
* { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
.wrap { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; }
.pill { cursor: pointer; border: 0; border-radius: 999px; padding: 8px 14px; font-size: 12px; color: #fff;
  background: #2e7d32; box-shadow: 0 2px 8px rgba(0,0,0,.35); }
.pill.warn { background: #ef6c00; } .pill.err { background: #b71c1c; } .pill.flagged { outline: 2px solid #ffeb3b; }
.panel { width: 360px; max-height: 60vh; overflow: auto; background: #1e1e1e; color: #eee; border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0,0,0,.5); padding: 12px; font-size: 12px; }
.panel h4 { margin: 0 0 6px; font-size: 13px; }
.status.ok { color: #81c784; } .status.warn { color: #ffb74d; } .status.err { color: #ef9a9a; }
.scan { color: #aaa; margin: 6px 0 8px; line-height: 1.4; }
.row { border-top: 1px solid #333; padding: 6px 0; cursor: pointer; }
.row:hover { background: #2a2a2a; }
.tag { display: inline-block; font-size: 10px; padding: 1px 6px; border-radius: 8px; margin-right: 6px; background: #424242; }
.tag.flag { background: #c62828; } .tag.soft { background: #f9a825; color: #000; }
.prev { color: #ccc; } .why { color: #ef9a9a; margin-top: 2px; } .meta { color: #888; margin-top: 2px; }
.scores { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.chip { font-size: 10px; padding: 1px 6px; border-radius: 8px; background: #333; color: #bbb; }
.chip.hot { background: #c62828; color: #fff; font-weight: 600; }
.chip.na { opacity: .5; }
.hdr { display: flex; justify-content: space-between; align-items: center; }
.clear { background: #424242; color: #eee; border: 0; border-radius: 6px; padding: 2px 8px; font-size: 11px; cursor: pointer; }
.clear:hover { background: #616161; }
.privacy { color: #888; font-size: 10px; margin-top: 6px; border-top: 1px solid #333; padding-top: 6px; }
.toasts { display: flex; flex-direction: column; gap: 8px; }
.toast { width: 340px; background: #b71c1c; color: #fff; border-radius: 10px; padding: 10px 12px; font-size: 12px;
  box-shadow: 0 4px 16px rgba(0,0,0,.5); position: relative; }
.toast b { display: block; margin-bottom: 4px; padding-right: 18px; }
.toast .x { position: absolute; top: 6px; right: 8px; cursor: pointer; background: none; border: 0; color: #fff; font-size: 14px; }
.toast .go { margin-top: 6px; background: rgba(255,255,255,.2); border: 0; color: #fff; border-radius: 6px; padding: 3px 8px; cursor: pointer; }
`;

function h(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text; // textContent only: page text is untrusted
  return e;
}

function ensureUI() {
  if (uiRoot && uiRoot.host.isConnected) return;
  if (!document.documentElement) return;
  const host = document.createElement("div");
  host.id = "feedguard-root";
  host.style.cssText =
    "all:initial;position:fixed;left:16px;bottom:16px;z-index:2147483647;";
  uiRoot = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = UI_CSS;
  const wrap = h("div", "wrap");
  wrap.id = "wrap";
  const toasts = h("div", "toasts");
  toasts.id = "toasts";
  const panel = h("div", "panel");
  panel.id = "panel";
  panel.hidden = true;
  const pill = h("button", "pill");
  pill.id = "pill";
  pill.addEventListener("click", () => {
    uiState.open = !uiState.open;
    renderUI();
  });
  wrap.append(toasts, panel, pill);
  uiRoot.append(style, wrap);
  document.documentElement.appendChild(host);
  renderUI();
}

function getStatus() {
  if (!currentUserId)
    return {
      cls: "warn",
      text: "Not logged in — sign in at localhost:3000, then reload this tab",
    };
  if (uiState.backendError) return { cls: "err", text: uiState.backendError };
  if (!currentSessionId) return { cls: "warn", text: "Starting session…" };
  return { cls: "ok", text: "Active" };
}

function renderUI() {
  ensureUI();
  if (!uiRoot) return;
  const st = getStatus();
  const pill = uiRoot.getElementById("pill");
  pill.className = "pill " + st.cls + (harmfulCount ? " flagged" : "");
  pill.textContent = `🛡️ FeedGuard · ${postsAnalyzed + commentsAnalyzed} analyzed · ${harmfulCount} flagged`;

  const panel = uiRoot.getElementById("panel");
  panel.hidden = !uiState.open;
  if (!uiState.open) return;
  panel.replaceChildren();

  const hdr = h("div", "hdr");
  hdr.append(h("h4", "", "FeedGuard"));
  const clearBtn = h("button", "clear", "Clear");
  clearBtn.addEventListener("click", () => {
    uiState.events.length = 0;
    renderUI();
  });
  hdr.append(clearBtn);
  panel.append(hdr);
  panel.append(h("div", "status " + st.cls, "Status: " + st.text));

  const s = uiState.scan;
  let scanText = "No scan yet.";
  if (s.at) {
    scanText =
      `Last scan: ${s.found} item(s) found (${s.posts} posts, ${s.comments} comments on screen) · ` +
      `${s.offscreen} off-screen · ${s.short} too short · ${s.waiting} still loading · ${s.done} already done`;
    if (s.found === 0)
      scanText +=
        " — NOTHING found on this page: Facebook's layout may not match the selectors.";
  }
  panel.append(h("div", "scan", scanText));
  panel.append(
    h(
      "div",
      "scan",
      `Posts analysed: ${postsAnalyzed} · Comments analysed: ${commentsAnalyzed}`,
    ),
  );

  if (!uiState.events.length)
    panel.append(h("div", "meta", "Nothing analysed yet — scroll the feed."));
  uiState.events.forEach((ev) => {
    const row = h("div", "row");
    const top = h("div");
    top.append(h("span", "tag", ev.type));
    if (ev.flagged) top.append(h("span", "tag flag", `FLAGGED ${ev.score}%`));
    else if (ev.note) top.append(h("span", "tag soft", ev.note));
    else top.append(h("span", "tag", "ok"));
    row.append(top, h("div", "prev", ev.preview));
    if (ev.chips && ev.chips.length) {
      const scores = h("div", "scores");
      ev.chips.forEach((c) =>
        scores.append(
          h(
            "span",
            "chip" + (c.hot ? " hot" : "") + (c.value === null ? " na" : ""),
            `${c.label} ${c.value === null ? "n/a" : c.value + "%"}`,
          ),
        ),
      );
      row.append(scores);
    }
    if (ev.reasons.length) row.append(h("div", "why", ev.reasons.join(" · ")));
    row.append(
      h(
        "div",
        "meta",
        `${ev.lang || "?"} · ${new Date(ev.ts).toLocaleTimeString()}`,
      ),
    );
    row.addEventListener("click", () => jumpTo(ev.el));
    panel.append(row);
  });
  panel.append(
    h(
      "div",
      "privacy",
      "🔒 This list lives only in this tab's memory. Nothing is saved — it is cleared when you reload or close the tab.",
    ),
  );
}

function jumpTo(el) {
  if (!el || !document.contains(el)) return;
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  const old = el.style.outline;
  el.style.setProperty("outline", "3px solid #ffeb3b", "important");
  setTimeout(() => (el.style.outline = old), 1800);
}

const MAX_EVENTS = 50; // keep only the latest N analysed items in memory

// The four signals shown per row. A signal is "n/a" when it does not apply
// (clickbait / fake-news are meaningless on comments, unreliable on Banglish,
// and fake-news is skipped for very short text). "hot" = this signal caused the flag.
function buildChips(data, type) {
  const sg = data.signals || {};
  const hot = new Set((data.reasons || []).map((r) => r.type));
  const pct = (v) => (typeof v === "number" ? Math.round(v * 100) : null);
  const skipCbFn = type === "comment" || !!data.limited;
  const fnSkipped = skipCbFn || !!(data.fake_news && data.fake_news.note);
  return [
    { label: "Toxicity", value: pct(sg.toxicity), hot: hot.has("toxicity") },
    {
      label: "Clickbait",
      value: skipCbFn ? null : pct(sg.clickbait),
      hot: hot.has("clickbait"),
    },
    {
      label: "Neg. emotion",
      value: pct(sg.negative_emotion),
      hot: hot.has("negative_emotion"),
    },
    {
      label: "Fake news",
      value: fnSkipped ? null : pct(sg.fake_news),
      hot: hot.has("fake_news"),
    },
  ];
}

function recordEvent(el, data, type, preview) {
  let note = "";
  if (data.suppressed_toxicity) note = `soft: ${data.suppressed_toxicity.type}`;
  else if (data.heavy_emotion) note = `heavy: ${data.heavy_emotion.emotion}`;
  uiState.events.unshift({
    ts: Date.now(),
    el,
    type,
    preview,
    flagged: !!data.is_harmful,
    score: Math.round((data.score || 0) * 100),
    chips: buildChips(data, type),
    reasons: (data.reasons || []).map(
      (r) => `${r.label} ${Math.round(r.score * 100)}%`,
    ),
    note,
    lang: data.lang,
  });
  while (uiState.events.length > MAX_EVENTS) uiState.events.pop();
  renderUI();
}

function highlightFlagged(el) {
  el.style.setProperty("outline", "2px solid #d32f2f", "important");
  el.style.setProperty("outline-offset", "-2px", "important");
}

function showToast(type, data, el) {
  ensureUI();
  if (!uiRoot) return;
  const box = uiRoot.getElementById("toasts");
  const t = h("div", "toast");
  t.append(
    h(
      "b",
      "",
      `🚨 Harmful ${type} detected (${Math.round(data.score * 100)}%)`,
    ),
  );
  (data.reasons || []).forEach((r) =>
    t.append(h("div", "", `• ${r.label} — ${Math.round(r.score * 100)}%`)),
  );
  if (data.limited) t.append(h("div", "", "ℹ️ Limited analysis (Banglish)"));
  const x = h("button", "x", "×");
  x.addEventListener("click", () => t.remove());
  const go = h("button", "go", "Show me");
  go.addEventListener("click", () => jumpTo(el));
  t.append(x, go);
  box.append(t);
  while (box.children.length > 3) box.removeChild(box.firstChild);
  setTimeout(() => t.remove(), 15000);
}

// ---- Timing: only analyse posts that are (a) top-level, (b) near the viewport,
// (c) whose text has stayed the same across two scans (fully rendered). ----
const pendingFingerprints = new WeakMap(); // post -> fingerprint seen last scan

function isNearViewport(el) {
  const r = el.getBoundingClientRect();
  const h = window.innerHeight;
  return r.bottom > -h * 0.5 && r.top < h * 1.5; // one half-screen of margin
}

// Posts/comments are not always [role="article"] (it varies by Facebook layout and by page:
// feed, photo viewer, reels ...). Collect several kinds of unit, then drop duplicates.
function collectCandidates() {
  const set = new Set(document.querySelectorAll('[role="article"]'));
  document
    .querySelectorAll(
      '[data-ad-preview="message"], [data-ad-comet-preview="message"]',
    )
    .forEach((m) => set.add(m));
  document
    .querySelectorAll('[aria-posinset], [data-pagelet^="FeedUnit"]')
    .forEach((w) => {
      if (
        !w.querySelector('[role="article"]') &&
        !w.closest('[role="article"]')
      )
        set.add(w);
    });
  const list = Array.from(set);
  // Articles are always kept (a comment article sits inside a post article on purpose).
  // Any other kind of unit is dropped if a bigger unit already contains it.
  return list.filter(
    (c) =>
      c.matches('[role="article"]') ||
      !list.some((o) => o !== c && o.contains(c)),
  );
}

function scanExistingPosts() {
  const s = {
    found: 0,
    posts: 0,
    comments: 0,
    offscreen: 0,
    short: 0,
    waiting: 0,
    done: 0,
    queued: 0,
    at: Date.now(),
  };
  let needRescan = false;

  collectCandidates().forEach((el) => {
    s.found++;
    if (!isNearViewport(el)) {
      s.offscreen++;
      return;
    }

    const type = el.matches('[role="article"]') ? getContentType(el) : "post";
    s[type === "post" ? "posts" : "comments"]++;
    const text = extractContent(el, type);
    // Need real words: skip emoji-only / name-only / empty content
    if (
      !text ||
      text.length < MIN_LEN[type] ||
      !/\p{L}/u.test(text) ||
      isGarbage(text)
    ) {
      s.short++;
      return;
    }

    const fingerprint = getTextFingerprint(text, type);
    if (el.dataset.feedguardDone === fingerprint) {
      s.done++;
      return;
    }

    // Require the same text on two consecutive scans -> finished rendering
    if (pendingFingerprints.get(el) !== fingerprint) {
      pendingFingerprints.set(el, fingerprint);
      s.waiting++;
      needRescan = true;
      return;
    }

    el.dataset.feedguardDone = fingerprint;
    s.queued++;
    enqueueAnalysis(el, text, fingerprint, type);
  });

  uiState.scan = s;
  renderUI();
  if (needRescan) scheduleScan();
}

// Start script when DOM is ready
document.addEventListener("DOMContentLoaded", initialize);
startObserver();

// Send session end stats when page unloads
window.addEventListener("beforeunload", () => {
  if (currentSessionId) {
    const sessionDurationMinutes = Math.round(
      (Date.now() - sessionStartTime) / 1000 / 60,
    );

    console.log(
      `📤 Session ending: ${postsAnalyzed} posts analyzed, ${harmfulCount} harmful`,
    );

    // Use sendBeacon to ensure data is sent even if page closes
    navigator.sendBeacon(
      `${API_BASE_URL}/sessions/${encodeURIComponent(currentSessionId)}/end`,
      JSON.stringify({
        screen_time_minutes: Math.max(1, sessionDurationMinutes),
        posts_analyzed: postsAnalyzed,
        harmful_posts_count: harmfulCount,
      }),
    );

    console.log("📤 Session ended via sendBeacon");
  }
});

console.log("✅ FeedGuard Content Script Ready - monitoring Facebook feed");
