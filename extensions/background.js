//extensions/background.js

console.log("🛡️ FeedGuard Background Service Worker Loaded");

// Listen for messages from content script
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  console.log("📨 Message received from content script:", request);

  if (request.action === "updateStats") {
    // Update badge with harmful content count
    chrome.action.setBadgeText({
      text: String(request.harmfulContentCount || 0),
    });

    // Set badge color
    chrome.action.setBadgeBackgroundColor({
      color: request.harmfulContentCount > 0 ? "#d32f2f" : "#4caf50",
    });

    console.log("✅ Badge updated:", request.harmfulContentCount);
    sendResponse({ status: "updated" });
  }
});

console.log("✅ Background script ready");
