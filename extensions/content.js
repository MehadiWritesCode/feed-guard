/*
 * FeedGuard - An AI-powered Chrome extension that protects your mental health on Facebook.
 * Copyright (C) 2026 Md. Mehadi Hasan
 *
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Licensed under the GNU AGPL-3.0-only, with additional terms under
 * Section 7 of the AGPL-3.0. See LICENSE and NOTICE for details.
 *
 * Original Author: Md. Mehadi Hasan
 */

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

// MutationObserver to detect new posts as they load
const observer = new MutationObserver(() => {
  scanExistingPosts();
});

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

// Send post to backend for toxicity analysis
async function analyzePost(postElement) {
  const textContent = extractPostText(postElement);

  // Skip if text is too short or session not started
  if (!textContent || textContent.length < 20 || !currentSessionId) {
    return;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/analyze/clickbait`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: textContent.substring(0, 500),
        user_id: currentUserId,
        session_id: currentSessionId,
      }),
    });

    if (!response.ok) {
      console.error("❌ Analysis request failed:", response.status);
      return;
    }

    const data = await response.json();
    postsAnalyzed++; // Increment counter

    console.log(
      `✅ Post analyzed (${postsAnalyzed}): toxicity=${Math.round(data.score * 100)}%`,
    );

    // If harmful content detected, show badge and update stats
    if (data.is_harmful) {
      harmfulCount++; // Increment harmful counter
      addWarningBadge(postElement, data);

      // Notify background script to update icon badge
      chrome.runtime.sendMessage({
        action: "updateStats",
        postsAnalyzed,
        harmfulContentCount: harmfulCount,
      });

      // Trigger a real Chrome desktop notification so it's not missed
      // even if the user scrolls past the inline badge.
      const dominantEmotion = data.emotion?.dominant_emotion;
      const reasonParts = [`${Math.round(data.score * 100)}% harmful`];
      if (dominantEmotion)
        reasonParts.push(`dominant emotion: ${dominantEmotion}`);

      chrome.runtime.sendMessage({
        action: "harmfulContentDetected",
        reason: `Post flagged — ${reasonParts.join(", ")}`,
      });

      // Persist stats to storage
      chrome.storage.local.set({
        feedguard_posts_analyzed: postsAnalyzed,
        feedguard_harmful_count: harmfulCount,
      });
    }
  } catch (error) {
    console.error("❌ Analysis error:", error);
  }
}

// Render a warning badge on harmful posts
function addWarningBadge(postElement, data) {
  // Avoid duplicate badges on same post
  if (postElement.dataset.badgeAdded) {
    return;
  }

  const badge = document.createElement("div");
  const score = Math.round(data.score * 100);

  // Create badge with strong styling to override Facebook CSS
  badge.className = "feedguard-warning-badge";
  badge.innerHTML = `🚨 Harmful Content Detected (${score}% confidence)`;

  // Use !important to ensure styling isn't overridden by Facebook
  badge.setAttribute(
    "style",
    `
    background: #d32f2f !important;
    color: white !important;
    padding: 8px 12px !important;
    border-radius: 4px !important;
    font-size: 12px !important;
    font-weight: bold !important;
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
  console.log(`✅ Badge added to post with ${score}% toxicity score`);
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
      console.log("📍 Scrolling detected... scanning for new posts");
      scanExistingPosts();
    }, 500),
  );

  // Periodic scan as fallback (MutationObserver might miss some changes)
  setInterval(scanExistingPosts, 3000);
}

// Scan current DOM for posts and analyze any new ones
function scanExistingPosts() {
  const posts = document.querySelectorAll('[role="article"]');

  if (posts.length === 0) {
    console.log("ℹ️ No posts found yet (Facebook may still be loading)");
    return;
  }

  console.log(`📍 Scanning ${posts.length} posts...`);

  posts.forEach((post, index) => {
    const textContent = extractPostText(post);

    // Skip posts with insufficient text
    if (!textContent || textContent.length < 20) {
      console.log(`  Post ${index}: ⏭️ Skipping (text too short)`);
      return;
    }

    // Check if post has already been analyzed using fingerprint
    const fingerprint = getTextFingerprint(textContent);
    if (post.dataset.feedguardFingerprint !== fingerprint) {
      post.dataset.feedguardFingerprint = fingerprint;
      console.log(`  Post ${index}: ✅ Found new content - analyzing...`);
      analyzePost(post);
    }
  });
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
