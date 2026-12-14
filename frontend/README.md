# ITAM.BOT frontend

React + TypeScript + Vite frontend for the ITAM.BOT Telegram Mini App. The visual
system follows the **Pulse** direction from the project design deck: charcoal
backgrounds, layered graphite surfaces, lavender actions, and warm peach accents.
The interface uses the system sans stack (Inter when available) so it stays smooth
and readable without loading a remote font.
## Visual system

- Background: `#111117`; primary surface: `#24232F`; raised surface: `#302F3A`.
- Main text: `#F4F2FB`; muted text: `#A7A5BC`; dividers: `#3B3A45`.
- Primary accent: lavender `#BCA7FF`; secondary accent: peach `#FFBC8A`.
- Typography: Inter with native system fallbacks; headings use medium weight and
  slightly tightened tracking. The design avoids external font requests.

## Local development

```powershell
cd frontend
npm install
npm run dev
```

By default, Vite proxies `/api/v1` to `http://localhost:8001`. Set
`VITE_API_BASE_URL` to the deployed API base ending in `/api/v1` when building
against a remote backend. See `.env.example`.

Outside Telegram, the app opens in a clearly labelled preview. Most preview actions
are in-memory only; the hidden-activity list is stored in this browser per profile
and is not synchronized with the backend. Inside Telegram, the frontend sends the original
`Telegram.WebApp.initData` to `POST /api/v1/auth/telegram` and keeps the bearer token
in memory only. It never authenticates from `initDataUnsafe`.

## Frontend structure

- **Product idea:** help MISIS/ITAM participants discover activities, meet people,
  plan participation, and record attendance. XP represents attendance only; it is
  not a skill assessment, academic credit, or proof of competency.
- `src/App.tsx` composes the app shell and navigation; `src/hooks/useAppController.ts`
  owns session state, data loading, and user/API actions.
- `src/components/pages/` contains the home, catalog, plans, community, profile, and
  organizer screens; `src/components/dialogs/` contains activity, member, and
  check-in dialogs. The page and dialog barrels are the single import points used
  by the app shell.
- `src/app-types.ts` defines shared UI state types, while `src/ui-formatters.ts`
  contains display formatting and labels used across screens.
- `src/api.ts` is the typed HTTP client; list requests follow backend `total`/`limit`
  pagination rather than stopping at the first page.
- `src/types.ts` contains the API-facing entity types; `src/utils.ts` holds shared
  date, status, and Russian pluralization helpers.
- `src/demo-data.ts` supplies preview data. Demo member profiles intentionally omit
  private Telegram identifiers and use `photo_url: null`.
- `src/main.tsx` mounts the app under an error boundary. Telegram integration types
  live in `src/telegram.d.ts`.

The UI covers activity discovery and registration, profile editing, member search,
schedule/attendance/registration history, recommendation reactions, mentor requests,
and organizer actions. Organizer access is always checked by protected backend
endpoints; hiding the organizer page is not treated as an authorization control.

The frontend follows the backend contract: Telegram sign-in via `POST /auth/telegram`;
activity discovery via `GET /activities` and `GET /recommendations`; participant
changes via `/me`, `/me/plans`, `/me/schedule`, `/me/registrations`, and
`/me/attendance`; organizer mutations via the protected activity, registration,
mentor-request, and check-in-token routes. The API client sends the backend's
pagination parameters and does not store bearer tokens in browser storage.

## Telegram setup

For local development with Docker and a temporary HTTPS URL, follow the root
[README](../README.md#открытие-mini-app-в-telegram). It explains where the BotFather
token goes, how to start the tunnel, and how to configure the Mini App URL.

For a separate deployment, serve the frontend and backend over HTTPS, set
`ITAM_BOT_TOKEN` on the backend, configure the exact frontend origin in
`ITAM_CORS_ORIGINS`, and point the bot's Mini App URL in BotFather at the frontend.
Never put the bot token in this folder, a Vite variable, or client-side code.
No public demo URL or test-bot credentials are committed here. A deployment owner
must provision the bot and HTTPS hosting before adding those links to documentation.

## Commands

- `npm run dev` — local Vite server.
- `npm run build` — TypeScript project check and production build.
- `npm run lint` — Oxlint.
- `npm test` — focused Vitest unit tests.
- `npm run preview` — serve the production build locally.
