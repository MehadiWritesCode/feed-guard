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
