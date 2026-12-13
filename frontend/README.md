# ITAM.BOT frontend

React + TypeScript + Vite frontend for the Telegram Mini App. The screens follow the
recommended **Aurora** direction from `ITAM_BOT_Дизайн_Космос.pptx`: deep blue
surfaces, a lavender-to-blue gradient feature card, intent-based recommendations,
compact activity lists, plans, community and participation passport.

## Local development

```powershell
cd frontend
npm install
npm run dev
```

By default, Vite proxies `/api/v1` to `http://localhost:8001`. Set
`VITE_API_BASE_URL` to the deployed API base ending in `/api/v1` when building
against a remote backend. See `.env.example`.

Outside Telegram, the app opens in a clearly labelled preview with synthetic data.
Those changes are in-memory only. Inside the Telegram Mini App, the frontend sends
the original `Telegram.WebApp.initData` to `POST /api/v1/auth/telegram` and keeps the
returned bearer token in memory only. It never authenticates from `initDataUnsafe`.

## Telegram setup

For local development with Docker and a temporary HTTPS URL, follow the root
[README](../README.md#открытие-mini-app-в-telegram). It explains where the BotFather
token goes, how to start the tunnel, and how to configure the Mini App URL.

For a separate deployment, serve the frontend and backend over HTTPS, set
`ITAM_BOT_TOKEN` on the backend, configure the exact frontend origin in
`ITAM_CORS_ORIGINS`, and point the bot's Mini App URL in BotFather at the frontend.
Never put the bot token in this folder, a Vite variable, or client-side code.

## Commands

- `npm run dev` — local Vite server.
- `npm run build` — TypeScript project check and production build.
- `npm run lint` — Oxlint.
- `npm run preview` — serve the production build locally.
