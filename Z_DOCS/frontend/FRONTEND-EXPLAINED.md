# Frontend (Dashboard) Explained

This doc walks through the important files inside `/frontend`, one by one, in simple
English. This is the Next.js website — the login page and the dashboard.

```
frontend/
├── app/
│   ├── page.tsx              → the login page (route: "/")
│   ├── layout.tsx            → the shared page wrapper (fonts, <html>, <body>)
│   ├── globals.css           → global Tailwind CSS styles
│   └── dashboard/
│       └── page.tsx          → the dashboard page (route: "/dashboard")
├── components/
│   ├── charts/
│   │   ├── MoodChart.tsx
│   │   └── ScreenTimeChart.tsx
│   └── ui/
│       └── Card.tsx
├── lib/
│   ├── api.ts                 → all functions that call the backend
│   └── supabase/
│       ├── client.ts          → Supabase connection for the browser
│       ├── server.ts          → Supabase connection for the server
│       └── middleware.ts      → keeps login session valid on every request
├── types/
│   └── database.types.ts      → TypeScript types matching the database (auto-generated)
├── proxy.ts                   → currently does nothing (see below)
├── next.config.ts             → Next.js build configuration
├── package.json                → list of dependencies and npm scripts
├── tsconfig.json                → TypeScript compiler settings
├── eslint.config.mjs            → code style/lint rules
└── postcss.config.mjs           → Tailwind CSS build configuration
```

---

## `app/page.tsx` — the login page (route `/`)

**Purpose:** The first page a user sees. Shows the FeedGuard logo, a short
description, feature bullet points, and a "Sign in with Google" button.

**What it does:**
1. On page load, it checks with Supabase if the user is **already** logged in
   (`supabase.auth.getSession()`). If yes, it immediately redirects to `/dashboard`.
2. While checking, it shows a spinning loading circle instead of a blank page.
3. Clicking "Sign in with Google" calls `supabase.auth.signInWithOAuth({ provider: "google" })`,
   which redirects the browser to Google's login screen, and afterward back to
   `/dashboard`.
4. If sign-in fails, an error message is shown directly on the page (not a browser
   popup).

---

## `app/layout.tsx` — the shared page wrapper

**Purpose:** Every page in a Next.js app is wrapped by a `layout.tsx`. This one is
simple: it sets the page `<title>` and `<meta description>` (used by browser tabs
and search engines), and wraps every page's content inside `<html>` and `<body>`.

---

## `app/dashboard/page.tsx` — the dashboard page (route `/dashboard`)

**Purpose:** The main report screen — shows stats cards, charts, and recent sessions.
This is the most complex file in the frontend.

**What it does, in order:**

1. **Auth check:** confirms the user is logged in with Supabase. If not, redirects
   back to `/`.

2. **Sends the user's ID to the extension:** using `window.postMessage(...)`, it
   broadcasts the logged-in user's real Supabase ID so `app-injector.js` (in the
   extension) can pick it up. This also happens in response to the extension asking
   for it, in case the first message was missed due to timing.

3. **Checks if the extension is active:** calls `waitForFeedGuardData(2000)` from
   `lib/api.ts`, which waits up to 2 seconds to see if `window.__feedguard_data__`
   has been set by the extension. If not detected, a yellow warning banner is shown
   ("FeedGuard extension not detected"), but the dashboard still loads normally with
   whatever data already exists in the database.

4. **Fetches all dashboard data in parallel:**
   - `fetchWeeklyReport(userId)` → calls `GET /report/weekly`
   - `fetchSessions(userId)` → calls `GET /sessions`
   - `fetchMoodData(userId, 7)` → calls `GET /mood`

5. **Shows loading / error states:** a spinner while loading, a friendly error screen
   with a "Retry" button if something fails.

6. **Renders the dashboard**, which includes:
   - **4 stat cards:** Posts Analyzed, Harmful Content, Screen Time, Addiction Risk
   - **"What's In Your Feed" section** (⚠️ currently always shows 0% / no emotion,
     because `fetchWeeklyReport()` in `lib/api.ts` drops `avg_toxicity_score`,
     `avg_clickbait_score` and `dominant_emotion`; see `analysis/limitation.md`): progress bars for toxicity % and clickbait %,
     the most common emotion, and a plain-English "takeaway" sentence generated based
     on the numbers (e.g. "Your feed has a noticeable amount of toxic content this
     week" if toxicity is above 30%).
   - **2 charts:** `MoodChart` (mood over the last 7 days) and `ScreenTimeChart`
     (screen time per day).
   - **Recent Sessions list:** each session shown as a card with date, posts
     analyzed, screen time, and a green "Safe session" or red "🚨 X harmful" label.

7. **Sign Out button:** clears the user ID in the extension (via `postMessage`), then
   calls `supabase.auth.signOut()`, then redirects to `/`.

---

## `components/charts/MoodChart.tsx`

**Purpose:** Draws a line chart of mood scores over time using the `recharts`
library.

**What it does:**
- Sorts mood entries by date (oldest to newest).
- Formats each date into a short label (e.g. "Aug 10").
- Renders a `LineChart` with the mood score (0–100) on the Y-axis and the date on the
  X-axis, styled in a dark theme to match the rest of the dashboard.

---

## `components/charts/ScreenTimeChart.tsx`

**Purpose:** Draws a bar chart of daily screen time using `recharts`.

**What it does:**
- Groups all sessions by calendar day, adding up `total_screen_time` (in minutes) for
  each day.
- Converts minutes into hours (rounded to 1 decimal place) for a cleaner chart.
- Renders a `BarChart` — one bar per day.

---

## `components/ui/Card.tsx`

**Purpose:** A tiny, reusable wrapper component for the dark, rounded-corner card
style used throughout the dashboard (`bg-gray-900`, border, padding, hover effect).
Saves repeating the same CSS classes everywhere.

> Note: the dashboard page (`app/dashboard/page.tsx`) currently writes its own card
> divs directly with the same classes instead of using this `Card` component — so
> `Card.tsx` exists but isn't actually used yet elsewhere in the code. It's ready to
> be reused if the dashboard is refactored later.

---

## `lib/api.ts` — the bridge between the frontend and the backend

**Purpose:** Every function that talks to the Python backend lives here, so page
components don't need to write raw `fetch()` calls themselves.

**Key functions:**

| Function | What it does |
| ---------- | ---------------- |
| `getUserId()` | Gets the current logged-in user's ID directly from Supabase (not from the extension) |
| `getSessionId()` | Reads the current session ID that the extension injected into `window.__feedguard_data__` |
| `isFeedGuardDataAvailable()` | Checks if the extension has injected any data yet |
| `waitForFeedGuardData(timeoutMs)` | Waits (checking every 50ms) up to a timeout for the extension's data to appear |
| `fetchWeeklyReport(userId)` | Calls `GET /report/weekly` and reshapes the response into a simpler object |
| `fetchSessions(userId)` | Calls `GET /sessions` |
| `fetchMoodData(userId, days)` | Calls `GET /mood` |
| `saveMoodEntry(userId, moodScore, contentExposure)` | Calls `POST /mood`, with a client-side check that `moodScore` is between 0–100 before even sending the request |
| `getUserSettings(userId)` | Calls `GET /settings` |
| `updateUserSettings(userId, settings)` | Calls `PUT /settings` |

> 💡 Note: `fetchWeeklyReport()` reshapes the backend's response but does not carry
> over every field the backend sends (for example `avg_clickbait_score`,
> `avg_toxicity_score`, `dominant_emotion`, and `emotion_breakdown` are not copied
> into the returned object here, even though the dashboard page's `Stats` interface
> expects them). This means those specific fields may come through as `undefined` on
> the dashboard unless this function is updated to pass them along.

---

## `lib/supabase/client.ts`

**Purpose:** Creates a Supabase connection meant to run **in the browser** (client
components — anything marked `"use client"`). Reads the public Supabase URL and
public anon key from environment variables.

## `lib/supabase/server.ts`

**Purpose:** Creates a Supabase connection meant to run **on the server** (during
server-side rendering), using Next.js's `cookies()` to read the login session from
the request. Needed because server code can't access browser storage directly.

## `lib/supabase/middleware.ts`

**Purpose:** Exports `updateSession()`, a helper meant to be called from Next.js
middleware on every request, to keep the login session's cookies fresh and valid.

> Note: `proxy.ts` (see below) is the file that would normally call this — but it
> currently doesn't call `updateSession()`, so this middleware helper is defined but
> not wired in yet.

---

## `proxy.ts`

**Purpose:** This looks like it's meant to be the Next.js middleware file (the
`config.matcher` at the bottom matches nearly every route, which is the standard
pattern for middleware). But its `proxy()` function currently just passes every
request through unchanged — it does not call `updateSession()` from
`lib/supabase/middleware.ts`.

> 💡 In a typical Supabase + Next.js setup, this file would be named `middleware.ts`
> and would call `updateSession(request)` to refresh login cookies on every page
> load. As it stands, this file exists but isn't doing that job yet — session
> refreshing currently relies on `client.ts` and `server.ts` handling it on their own
> when pages load.

---

## `types/database.types.ts`

**Purpose:** Auto-generated TypeScript types that describe the exact shape of every
database table (see `02-DATABASE-SCHEMA.md` for the full breakdown of what's in
here). This file is usually regenerated automatically from Supabase using their CLI
— it should not be hand-edited, since any manual changes would be lost the next time
it's regenerated.

---

## Other config files (quick summary)

| File | Purpose |
| ------ | ---------- |
| `package.json` | Lists dependencies (Next.js, React, Supabase, Recharts, Tailwind) and npm scripts (`dev`, `build`, `start`, `lint`) |
| `next.config.ts` | Next.js build/runtime settings |
| `tsconfig.json` | TypeScript compiler rules (e.g. strict type checking) |
| `eslint.config.mjs` | Code style rules, checked by `npm run lint` |
| `postcss.config.mjs` | Wires up Tailwind CSS into the build process |
| `AGENTS.md` / `CLAUDE.md` | Notes for AI coding assistants, not for human developers — reminds any AI tool to check the local Next.js docs before writing code, since this project may use a newer Next.js version than the AI's training data knows about |
