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

//extensions/background.js

console.log("🛡️ FeedGuard Background Service Worker Loaded");

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  console.log("📨 Message received:", request);

  if (request.action === "updateStats") {
    chrome.action.setBadgeText({
      text: String(request.harmfulContentCount || 0),
    });

    chrome.action.setBadgeBackgroundColor({
      color: request.harmfulContentCount > 0 ? "#d32f2f" : "#4caf50",
    });

    console.log("✅ Badge updated:", request.harmfulContentCount);
    sendResponse({ status: "updated" });
    return;
  }

  if (request.action === "harmfulContentDetected") {
    chrome.notifications.create({
      type: "basic",
      iconUrl: "images/icon128.png",
      title: "⚠️ Harmful Content Detected",
      message: request.reason || "A post in your feed may be harmful.",
      priority: 2,
    });

    console.log("🔔 Notification shown:", request.reason);
    sendResponse({ status: "notified" });
    return;
  }

  if (request.action === "setAuthUserId") {
    const { userId } = request;

    if (!userId) {
      sendResponse({ status: "error", message: "userId missing" });
      return;
    }

    chrome.storage.local.get(["feedguard_user_id"], (existing) => {
      const changed = existing.feedguard_user_id !== userId;

      chrome.storage.local.set({ feedguard_user_id: userId }, () => {
        console.log(
          changed
            ? `✅ Auth UUID updated: ${userId}`
            : `ℹ️ Auth UUID unchanged: ${userId}`,
        );
        sendResponse({ status: "stored", userId, changed });
      });
    });

    return true;
  }

  if (request.action === "clearAuthUserId") {
    chrome.storage.local.remove(
      ["feedguard_user_id", "feedguard_session_id"],
      () => {
        console.log("🧹 Auth UUID cleared (logged out)");
        sendResponse({ status: "cleared" });
      },
    );
    return true; // async
  }
});

console.log("✅ Background script ready");
