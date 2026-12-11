# STRIKE//OS Frontend

React 19 + TypeScript + Vite UI for live match discovery, player intelligence, and Grand League lineup construction.

## Development

```bash
npm ci
npm run dev
```

Vite proxies `/api` requests to the FastAPI backend on `http://127.0.0.1:8000` (see `vite.config.ts`).

## Checks & Build

```bash
npx tsc -b
npm run lint
npm run build
```

Note: Do not commit `frontend/dist` — production builds are generated at Docker/CI build time and served by `gl_engine/web_app.py`.
