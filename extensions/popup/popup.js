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
