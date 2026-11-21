// extensions/content.js
// FeedGuard Chrome Extension - Content Script for Facebook Feed Analysis

console.log("🛡️ FeedGuard Content Script Loading...");

const API_BASE_URL = "http://localhost:8000";

// Global state variables
let currentUserId = null;
let currentSessionId = null;
let postsAnalyzed = 0;
let harmfulCount = 0;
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

// Create a fingerprint of post text to avoid duplicate analysis
function getTextFingerprint(text) {
  return `${text.length}:${text.substring(0, 80)}`;
}

// Extract meaningful post text from Facebook's nested DOM structure
function extractPostText(article) {
  // Try multiple selectors in order of specificity
  const selectors = [
    'div[role="feed"] p', // Normal post paragraph text
    'span[role="textbox"]', // Comment box text
    '[class*="message"]', // Elements with message class
    'div[data-testid*="post"]', // Facebook test data attributes
    'p[class*="post"]', // Post paragraphs
  ];

  // First pass: try specific selectors
  for (const selector of selectors) {
    const element = article.querySelector(selector);
    if (element) {
      const text = element.innerText?.trim();
      if (text && text.length > 20) {
        return text;
      }
    }
  }

  // Second pass: collect all text and return longest chunk
  const texts = [];
  article.querySelectorAll("p, span, div").forEach((elem) => {
    const text = elem.innerText?.trim();
    if (text && text.length > 15) {
      // Skip buttons and metadata
      if (!text.match(/^(Like|Comment|Share|Reply|👍|❤️|😂|😮|😢|🔥)/i)) {
        texts.push(text);
      }
    }
  });

  if (texts.length > 0) {
    return texts.sort((a, b) => b.length - a.length)[0];
  }

  // Fallback: return all article text if nothing else works
  const fallbackText = article.innerText?.trim() || "";
  if (fallbackText.length > 20) {
    return fallbackText;
  }

  return null;
}

// ---- Analysis queue: max 2 requests at once, results cached by text ----
const MAX_CONCURRENT = 2;
const analysisQueue = [];
let activeRequests = 0;
const resultCache = new Map(); // fingerprint -> response data
let lastNotificationAt = 0;
const NOTIFY_COOLDOWN_MS = 30000;

function enqueueAnalysis(postElement, text, fingerprint) {
  if (resultCache.has(fingerprint)) {
    handleResult(postElement, resultCache.get(fingerprint));
    return;
  }
  analysisQueue.push({ postElement, text, fingerprint });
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

async function runJob({ postElement, text, fingerprint }) {
  if (!currentSessionId || !currentUserId) return;
  // Post scrolled away / removed while waiting in queue
  if (!document.contains(postElement)) return;
  try {
    const response = await fetch(`${API_BASE_URL}/analyze/clickbait`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: text.substring(0, 1000),
        user_id: currentUserId,
        session_id: currentSessionId,
      }),
    });
    if (!response.ok) {
      console.error("❌ Analysis request failed:", response.status);
      delete postElement.dataset.feedguardDone; // allow retry
      return;
    }
    const data = await response.json();
    resultCache.set(fingerprint, data);
    postsAnalyzed++;
    handleResult(postElement, data);
  } catch (error) {
    console.error("❌ Analysis error:", error);
    delete postElement.dataset.feedguardDone;
  }
}

function handleResult(postElement, data) {
  console.log(
    `✅ Post analyzed (${postsAnalyzed}): harm=${Math.round(data.score * 100)}% ` +
      `emotion=${data.emotion?.dominant_emotion} sentiment=${data.sentiment?.sentiment_label}`,
  );
  chrome.storage.local.set({ feedguard_posts_analyzed: postsAnalyzed });

  if (!data.is_harmful) return;

  harmfulCount++;
  addWarningBadge(postElement, data);

  chrome.runtime.sendMessage({
    action: "updateStats",
    postsAnalyzed,
    harmfulContentCount: harmfulCount,
  });
  chrome.storage.local.set({ feedguard_harmful_count: harmfulCount });

  // Throttle desktop notifications — the inline badge already marks every post.
  const now = Date.now();
  if (now - lastNotificationAt > NOTIFY_COOLDOWN_MS) {
    lastNotificationAt = now;
    const top = data.reasons?.[0]?.label || "Harmful content";
    chrome.runtime.sendMessage({
      action: "harmfulContentDetected",
      reason: `Post flagged — ${top}`,
    });
  }
}

// Render a warning badge that explains WHY the post was flagged
function addWarningBadge(postElement, data) {
  if (postElement.dataset.badgeAdded) return;

  const badge = document.createElement("div");
  badge.className = "feedguard-warning-badge";

  const pct = Math.round(data.score * 100);
  const title = document.createElement("div");
  title.textContent = `🚨 FeedGuard warning (${pct}%)`;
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
  const posts = document.querySelectorAll('[role="article"]');
  let needRescan = false;

  posts.forEach((post) => {
    // Skip comments: they are role="article" nested inside a post
    if (post.parentElement && post.parentElement.closest('[role="article"]'))
      return;
    if (!isNearViewport(post)) return;

    const textContent = extractPostText(post);
    if (!textContent || textContent.length < 20) return;

    const fingerprint = getTextFingerprint(textContent);
    if (post.dataset.feedguardDone === fingerprint) return; // already handled

    // Require the same text on two consecutive scans -> post finished rendering
    if (pendingFingerprints.get(post) !== fingerprint) {
      pendingFingerprints.set(post, fingerprint);
      needRescan = true;
      return;
    }

    post.dataset.feedguardDone = fingerprint;
    enqueueAnalysis(post, textContent, fingerprint);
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
