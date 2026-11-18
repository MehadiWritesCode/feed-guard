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

document.addEventListener("DOMContentLoaded", () => {
  // Load stats from storage
  chrome.storage.local.get(["stats"], (result) => {
    if (result.stats) {
      document.getElementById("count").textContent =
        result.stats.postsAnalyzed || 0;
      document.getElementById("harmful").textContent =
        result.stats.harmfulContentCount || 0;
    }
  });

  // Dashboard button
  document.getElementById("dashboard-btn").addEventListener("click", () => {
    chrome.tabs.create({ url: "http://localhost:3000/dashboard" });
  });

  // Settings button
  document.getElementById("settings-btn").addEventListener("click", () => {
    chrome.runtime.openOptionsPage();
  });
});

// Update stats when message received
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === "updateStats") {
    document.getElementById("count").textContent = request.postsAnalyzed;
    document.getElementById("harmful").textContent =
      request.harmfulContentCount;
  }
});
