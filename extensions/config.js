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

// extensions/config.js

const CONFIG = {
  API_BASE_URL: "http://localhost:8000",
  ENDPOINTS: {
    HEALTH: "/health",
    CLICKBAIT: "/analyze/clickbait",
    EMOTION: "/analyze/emotion",
    SENTIMENT: "/analyze/sentiment",
    FULL_ANALYSIS: "/analyze/full",
    SESSION_START: "/sessions/start",
    SESSION_END: "/sessions/end",
    WEEKLY_REPORT: "/report/weekly",
  },
  SETTINGS: {
    AUTO_ANALYZE: true,
    SHOW_BADGES: true,
    MIN_CONFIDENCE: 0.5,
    DETOX_MODE: false,
  },
};
