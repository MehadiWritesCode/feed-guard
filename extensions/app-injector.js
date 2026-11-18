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

// extensions/app-injector.js

console.log("🛡️ FeedGuard App Injector Loading...");

function sendUserIdToExtension(userId) {
  if (!userId) {
    chrome.runtime.sendMessage({ action: "clearAuthUserId" });
    console.log("🧹 Cleared auth UUID (logout received)");
    return;
  }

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

// dashboard পেজ (page.tsx) থেকে postMessage শোনা
window.addEventListener("message", (event) => {
  if (event.origin !== window.location.origin) return;
  if (!event.data || event.data.source !== "feedguard-dashboard") return;

  if (event.data.type === "AUTH_USER_ID") {
    console.log("📨 Received AUTH_USER_ID from dashboard:", event.data.userId);
    sendUserIdToExtension(event.data.userId);
  }
});

window.postMessage(
  { source: "feedguard-extension", type: "REQUEST_AUTH_USER_ID" },
  window.location.origin,
);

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

console.log("✅ App Injector Ready");
