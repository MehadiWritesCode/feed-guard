# FeedGuard Dashboard (frontend)

The website part of [FeedGuard](../README.md): a login page and a personal dashboard that
shows what the Facebook feed has been like for the signed-in user (posts analyzed, harmful
content, screen time, mood trend).

Built with **Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 · Recharts**,
with **Supabase** for Google sign-in and data. It does no AI itself: all analysis happens in
the [backend](../backend), which the Chrome extension calls while you browse Facebook.

> This project uses Next.js 16, whose conventions differ from older versions. If you edit
> routing or middleware code, check the docs bundled in `node_modules/next/dist/docs/`.

---

## Pages

| Route        | File                     | What it does                                                                                           |
| ------------ | ------------------------ | ------------------------------------------------------------------------------------------------------ |
| `/`          | `app/page.tsx`           | Login page. "Sign in with Google" (Supabase OAuth). Already signed in → redirects to `/dashboard`.     |
| `/dashboard` | `app/dashboard/page.tsx` | Stat cards, "What's in your feed" breakdown, mood chart, screen-time chart, recent sessions, sign out. |

---

## Quick start

**Requirements:** Node.js 20+, a Supabase project with Google sign-in enabled, and the
[backend](../backend) running (default `http://localhost:8000`).

```bash
cd frontend
npm install
```

Create **`.env.local`** (it is git-ignored, never commit it):

```bash
NEXT_PUBLIC_SUPABASE_URL=https://<your-project>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<your Supabase anon (public) key>
NEXT_PUBLIC_API_URL=http://localhost:8000      # optional, this is the default
```

Then:

```bash
npm run dev      # http://localhost:3000
```

| Script          | What it does                       |
| --------------- | ---------------------------------- |
| `npm run dev`   | development server with hot reload |
| `npm run build` | production build                   |
| `npm start`     | serve the production build         |
| `npm run lint`  | ESLint                             |

### Google sign-in setup (Supabase)

In the Supabase dashboard, enable the Google provider and add your site URL and
`http://localhost:3000/dashboard` to **Authentication → URL Configuration → Redirect URLs**.
If sign-in loops back to the login page, a missing redirect URL is the usual reason.

> Use only the **anon** key in the frontend. Never put the Supabase `service_role` key in
> any `NEXT_PUBLIC_*` variable: those values are shipped to every visitor's browser.

---

## Project structure

```
frontend/
├── app/
│   ├── page.tsx               login page (/)
│   ├── layout.tsx             shared <html>/<body>, title and metadata
│   ├── globals.css            Tailwind styles
│   └── dashboard/page.tsx     dashboard (/dashboard)
├── components/
│   ├── charts/
│   │   ├── MoodChart.tsx          line chart: mood over the last 7 days
│   │   └── ScreenTimeChart.tsx    bar chart: screen time per day
│   └── ui/Card.tsx            small reusable dark card (not used by the dashboard yet)
├── lib/
│   ├── api.ts                 every call to the backend + the bridge to the extension
│   └── supabase/
│       ├── client.ts              Supabase client for the browser
│       ├── server.ts              Supabase client for server code
│       └── middleware.ts          keeps the login session fresh
├── types/database.types.ts    TypeScript types of the Supabase tables (generated)
├── proxy.ts                   Next.js 16 request proxy; currently passes every request through
└── next.config.ts, tsconfig.json, eslint.config.mjs, postcss.config.mjs
```

---

## How it fits together

```
 Facebook tab                         Dashboard tab (this app)
 ┌──────────────────┐                ┌───────────────────────────┐
 │ Chrome extension │  analyzes      │ Next.js dashboard         │
 │  content.js      │──────────┐     │  reads reports            │
 └──────────────────┘          ▼     └──────────┬────────────────┘
                        ┌───────────────┐       │ fetch (lib/api.ts)
                        │ FastAPI       │◀──────┘
                        │ backend + ML  │──▶ Supabase (Postgres + Auth)
                        └───────────────┘
```

- **Auth:** Google sign-in through Supabase. The dashboard uses the real Supabase user id
  for every request, so each user only sees their own data.
- **Extension bridge:** after login the dashboard sends the user id to the extension with
  `window.postMessage`, and reads session data the extension injects as
  `window.__feedguard_data__`. If the extension is not detected within 2 seconds a yellow
  banner appears; the dashboard still loads whatever is already in the database.
- **Backend calls** (all in `lib/api.ts`, base URL from `NEXT_PUBLIC_API_URL`):

| Function                                 | Backend endpoint        |
| ---------------------------------------- | ----------------------- |
| `fetchWeeklyReport(userId)`              | `GET /report/weekly`    |
| `fetchSessions(userId)`                  | `GET /sessions`         |
| `fetchMoodData(userId, days)`            | `GET /mood`             |
| `saveMoodEntry(userId, score, exposure)` | `POST /mood`            |
| `getUserSettings` / `updateUserSettings` | `GET` / `PUT /settings` |

Endpoint details: [`Z_DOCS/BACKEND-API.md`](../Z_DOCS/BACKEND-API.md).

---

## Troubleshooting

| Symptom                                          | Likely cause / fix                                                                                |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| Blank page or `Invalid supabaseUrl` error        | `.env.local` missing or misspelled; restart `npm run dev` after editing it                        |
| Login redirects back to `/` forever              | Redirect URL not added in Supabase, or Google provider not enabled                                |
| Dashboard shows an error screen with "Retry"     | the backend is not running or `NEXT_PUBLIC_API_URL` points to the wrong address (also check CORS) |
| Yellow "FeedGuard extension not detected" banner | extension not installed/loaded, or no Facebook tab opened yet; harmless for viewing old data      |
| Mood or screen-time chart says "No data yet"     | no sessions or mood entries saved for this account yet                                            |

More in [`Z_DOCS/TROUBLESHOOTING.md`](../Z_DOCS/TROUBLESHOOTING.md).

---

## More documentation

- File-by-file walkthrough of this app: [`Z_DOCS/FRONTEND-EXPLAINED.md`](../Z_DOCS/FRONTEND-EXPLAINED.md)
- Whole-project setup: [`Z_DOCS/SETUP-GUIDE.md`](../Z_DOCS/SETUP-GUIDE.md)
- Database tables: [`Z_DOCS/DATABASE-SCHEMA.md`](../Z_DOCS/DATABASE-SCHEMA.md)

## License

AGPL-3.0-only, copyright © 2026 Md. Mehadi Hasan. See [`LICENSE`](../LICENSE) and
[`NOTICE.md`](../NOTICE.md) in the repository root.
