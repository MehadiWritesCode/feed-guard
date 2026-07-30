// extensions/content.js

console.log("🛡️ FeedGuard Content Script Loading...");

const API_BASE_URL = "http://localhost:8000";

let currentUserId = null;
let currentSessionId = null;
let postsAnalyzed = 0;
let harmfulCount = 0;
let sessionStartTime = Date.now();

// Initialize on page load
async function initialize() {
  try {
    // Check if we have an existing user_id in extension storage
    chrome.storage.local.get(["feedguard_user_id"], async (result) => {
      if (result.feedguard_user_id) {
        currentUserId = result.feedguard_user_id;
        console.log("✅ Using stored Supabase auth user ID:", currentUserId);
      } else {
        // Fallback: generate anonymous ID (this will still have FK issues in DB unless backend handles it)
        currentUserId = `anon_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
        console.log("⚠️ No auth found, using anon ID:", currentUserId);

        // Try to save it for future reference
        chrome.storage.local.set({ feedguard_user_id: currentUserId });
      }

      console.log("👤 Final User ID:", currentUserId);
      startSession();
    });
  } catch (error) {
    console.error("❌ Initialization error:", error);
    startSession();
  }
}

async function startSession() {
  if (!currentUserId) {
    console.error("❌ Cannot start session: no user ID");
    return;
  }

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

    console.log("✅ Session started:", currentSessionId);

    // Save session ID to storage
    chrome.storage.local.set({
      feedguard_session_id: currentSessionId,
      feedguard_session_start: sessionStartTime,
    });
  } catch (error) {
    console.error("❌ Session start error:", error);
  }
}

// Monitor for new posts on Facebook
const observer = new MutationObserver(() => {
  const posts = document.querySelectorAll('[data-testid="post"]');
  posts.forEach((post) => {
    if (!post.hasAttribute("data-feedguard-analyzed")) {
      analyzePost(post);
      post.setAttribute("data-feedguard-analyzed", "true");
    }
  });
});

async function analyzePost(postElement) {
  const textContent = postElement.innerText;

  // Skip if text too short or no session
  if (!textContent || textContent.length < 10 || !currentSessionId) {
    return;
  }

  try {
    // Use POST instead of GET to avoid logging post text in server logs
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
    postsAnalyzed++;

    console.log(`📊 Post analyzed (${postsAnalyzed}):`, data.score);

    if (data.is_harmful) {
      harmfulCount++;
      addWarningBadge(postElement, data);

      // Send message to background script to update badge
      chrome.runtime.sendMessage({
        action: "updateStats",
        postsAnalyzed,
        harmfulContentCount: harmfulCount,
      });

      // Also update extension storage
      chrome.storage.local.set({
        feedguard_posts_analyzed: postsAnalyzed,
        feedguard_harmful_count: harmfulCount,
      });
    }
  } catch (error) {
    console.error("❌ Analysis error:", error);
  }
}

function addWarningBadge(postElement, data) {
  const badge = document.createElement("div");
  const score = Math.round(data.score * 100);

  badge.innerHTML = `
    <div style="
      background: #d32f2f;
      color: white;
      padding: 8px 12px;
      border-radius: 4px;
      font-size: 12px;
      font-weight: bold;
      margin: 8px 0;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      box-shadow: 0 2px 4px rgba(0,0,0,0.3);
    ">
      ⚠️ Harmful Content Detected (${score}% confidence)
    </div>
  `;

  postElement.insertBefore(badge, postElement.firstChild);
}

// Start observing when DOM is ready
function startObserver() {
  if (!document.body) {
    console.log("⏳ Waiting for document.body...");
    setTimeout(startObserver, 100);
    return;
  }

  observer.observe(document.body, {
    childList: true,
    subtree: true,
  });
  console.log("✅ Observer started, monitoring for posts...");
}

// Initialize
document.addEventListener("DOMContentLoaded", initialize);
startObserver();

// End session and send stats when page unload
window.addEventListener("beforeunload", () => {
  if (currentSessionId) {
    const sessionDurationMinutes = Math.round(
      (Date.now() - sessionStartTime) / 1000 / 60,
    );

    // Use sendBeacon for reliability (works even if fetch is cancelled)
    navigator.sendBeacon(
      `${API_BASE_URL}/sessions/${encodeURIComponent(currentSessionId)}/end`,
      JSON.stringify({
        screen_time_minutes: Math.max(1, sessionDurationMinutes), // At least 1 minute
        posts_analyzed: postsAnalyzed,
        harmful_posts_count: harmfulCount,
      }),
    );

    console.log("✅ Session ended via sendBeacon");
  }
});

console.log("🛡️ FeedGuard Content Script Ready");
