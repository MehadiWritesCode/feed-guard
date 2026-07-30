// extensions/app-injector.js

console.log("🛡️ FeedGuard App Injector Loading...");

function findSupabaseUserId() {
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (!key || !key.startsWith("sb-") || !key.endsWith("-auth-token")) {
        continue;
      }

      const raw = localStorage.getItem(key);
      if (!raw) continue;

      const parsed = JSON.parse(raw);
      // Supabase v2 shape: { access_token, user: { id, ... }, ... }
      const userId = parsed?.user?.id || parsed?.currentSession?.user?.id;

      if (userId) {
        return userId;
      }
    }
  } catch (err) {
    console.error("❌ Failed to parse Supabase session:", err);
  }
  return null;
}

function sendUserIdToExtension(userId) {
  if (!userId) return;

  chrome.runtime.sendMessage(
    { action: "setAuthUserId", userId },
    (response) => {
      if (chrome.runtime.lastError) {
        console.error(
          "❌ Failed to send userId to background:",
          chrome.runtime.lastError.message,
        );
        return;
      }
      console.log("✅ Real Supabase UUID sent to extension:", userId, response);
    },
  );
}

function syncAuthState() {
  const userId = findSupabaseUserId();

  if (userId) {
    sendUserIdToExtension(userId);
  } else {
    console.log("ℹ️ No Supabase session found yet (user may not be logged in)");
    chrome.runtime.sendMessage({ action: "clearAuthUserId" });
  }
}

function initialSync() {
  syncAuthState();
  setTimeout(syncAuthState, 1000);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initialSync);
} else {
  initialSync();
}

window.addEventListener("storage", (event) => {
  if (
    event.key &&
    event.key.startsWith("sb-") &&
    event.key.endsWith("-auth-token")
  ) {
    console.log("🔄 Supabase auth state changed, re-syncing...");
    syncAuthState();
  }
});

chrome.storage.local.get(
  [
    "feedguard_session_id",
    "feedguard_posts_analyzed",
    "feedguard_harmful_count",
  ],
  (result) => {
    if (chrome.runtime.lastError) {
      console.error("❌ Storage access error:", chrome.runtime.lastError);
      return;
    }

    window.__feedguard_data__ = {
      sessionId: result.feedguard_session_id || null,
      postsAnalyzed: result.feedguard_posts_analyzed || 0,
      harmfulCount: result.feedguard_harmful_count || 0,
    };

    console.log(
      "✅ FeedGuard status injected into window:",
      window.__feedguard_data__,
    );

    window.dispatchEvent(
      new CustomEvent("feedguard-data-ready", {
        detail: window.__feedguard_data__,
      }),
    );
  },
);

console.log("🛡️ FeedGuard App Injector Ready");
