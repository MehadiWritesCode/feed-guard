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
      return;
    }

    const data = await response.json();
    currentSessionId = data.session_id;
    sessionStartTime = Date.now();
    postsAnalyzed = 0; // Reset counters for new session
    harmfulCount = 0;

    console.log("✅ Session started:", currentSessionId);

    chrome.storage.local.set({
      feedguard_session_id: currentSessionId,
      feedguard_session_start: sessionStartTime,
    });
  } catch (error) {
    console.error("❌ Session start error:", error);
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

function isChromeLine(line) {
  return CHROME_RE.test(line.trim());
}

// Pure function (unit-testable): raw innerText -> clean body text
function cleanLines(raw, type, author) {
  let lines = (raw || "")
    .split(/\n+/)
    .map((l) => l.trim())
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
    .map((n) => n.innerText.trim())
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
      delete el.dataset.feedguardDone; // allow retry
      return;
    }
    const data = await response.json();
    resultCache.set(fingerprint, data);
    if (type === "post") postsAnalyzed++;
    else commentsAnalyzed++;
    handleResult(el, data, type, preview);
  } catch (error) {
    console.error("❌ Analysis error:", error);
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

  if (!data.is_harmful) return;

  harmfulCount++;
  addWarningBadge(el, data, type);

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

// ---- Timing: only analyse posts that are (a) top-level, (b) near the viewport,
// (c) whose text has stayed the same across two scans (fully rendered). ----
const pendingFingerprints = new WeakMap(); // post -> fingerprint seen last scan

function isNearViewport(el) {
  const r = el.getBoundingClientRect();
  const h = window.innerHeight;
  return r.bottom > -h * 0.5 && r.top < h * 1.5; // one half-screen of margin
}

function scanExistingPosts() {
  // Candidates: every [role="article"] (posts AND comments) + standalone post-message
  // blocks (e.g. the photo/video viewer, where the main post is not an article).
  const candidates = new Set(document.querySelectorAll('[role="article"]'));
  document
    .querySelectorAll(
      '[data-ad-preview="message"], [data-ad-comet-preview="message"]',
    )
    .forEach((m) => {
      if (!m.closest('[role="article"]')) candidates.add(m);
    });

  let needRescan = false;

  candidates.forEach((el) => {
    if (!isNearViewport(el)) return;

    const type = el.matches('[role="article"]') ? getContentType(el) : "post";
    const text = extractContent(el, type);
    // Need real words: skip emoji-only / name-only / empty content
    if (!text || text.length < MIN_LEN[type] || !/\p{L}/u.test(text)) return;

    const fingerprint = getTextFingerprint(text, type);
    if (el.dataset.feedguardDone === fingerprint) return; // already handled

    // Require the same text on two consecutive scans -> finished rendering
    if (pendingFingerprints.get(el) !== fingerprint) {
      pendingFingerprints.set(el, fingerprint);
      needRescan = true;
      return;
    }

    el.dataset.feedguardDone = fingerprint;
    enqueueAnalysis(el, text, fingerprint, type);
  });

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
