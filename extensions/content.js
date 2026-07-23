console.log("🛡️ FeedGuard Content Script Loading...");

const API_BASE_URL = "http://localhost:8000";

let currentUserId = null;
let currentSessionId = null;
let postsAnalyzed = 0;
let harmfulCount = 0;

// Initialize on page load
function initialize() {
  currentUserId = localStorage.getItem("feedguard_user_id");
  if (!currentUserId) {
    currentUserId = `anon_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    localStorage.setItem("feedguard_user_id", currentUserId);
  }

  console.log("👤 User ID:", currentUserId);
  startSession();
}

async function startSession() {
  try {
    const response = await fetch(
      `${API_BASE_URL}/sessions/start?user_id=${currentUserId}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      },
    );

    const data = await response.json();
    currentSessionId = data.session_id;
    console.log("✅ Session started:", currentSessionId);
  } catch (error) {
    console.error("❌ Session start error:", error);
  }
}

// Monitor for new posts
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
  if (!textContent || textContent.length < 10 || !currentSessionId) return;

  try {
    const params = new URLSearchParams({
      text: textContent.substring(0, 500),
      user_id: currentUserId,
      session_id: currentSessionId,
    });

    const response = await fetch(`${API_BASE_URL}/analyze/clickbait?${params}`);
    const data = await response.json();

    postsAnalyzed++;
    console.log(`📊 Post analyzed (${postsAnalyzed}):`, data.score);

    if (data.is_harmful) {
      harmfulCount++;
      addWarningBadge(postElement, data);

      chrome.runtime.sendMessage({
        action: "updateStats",
        postsAnalyzed,
        harmfulContentCount: harmfulCount,
      });
    }
  } catch (error) {
    console.error("❌ Analysis error:", error);
  }
}

function addWarningBadge(postElement, data) {
  const badge = document.createElement("div");
  badge.innerHTML = `
    <div style="
      background: #d32f2f;
      color: white;
      padding: 8px 12px;
      border-radius: 4px;
      font-size: 12px;
      font-weight: bold;
      margin: 8px 0;
    ">
      ⚠️ Harmful Content (Score: ${Math.round(data.score * 100)}%)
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
  console.log("✅ Observer started successfully");
}

// Initialize
document.addEventListener("DOMContentLoaded", initialize);
startObserver();

// Save session on page unload
window.addEventListener("beforeunload", async () => {
  if (currentSessionId) {
    try {
      await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/end`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          screen_time_minutes: Math.round(Date.now() / 1000 / 60),
        }),
      });
      console.log("✅ Session ended");
    } catch (error) {
      console.error("❌ Session end error:", error);
    }
  }
});

console.log("🛡️ FeedGuard Content Script Ready");
