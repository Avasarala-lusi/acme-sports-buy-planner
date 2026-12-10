# Buy Planner Web App

React + TypeScript frontend for the planning API (`api/main.py`).

Requires Node.js 20+; see the [root README](../README.md) for full setup and verification commands.

## Development

Start the API from the repository root, then start the Vite dev server:

```bash
python -m uvicorn api.main:app --port 8000
```

```bash
cd frontend && npm ci && npm run dev
```

Open http://localhost:5173. Requests to `/api/*` proxy to port 8000 (override via `API_PROXY_TARGET` in `frontend/.env`).

## Production Build

```bash
cd frontend && npm run build
```

When `frontend/dist/` is present, the FastAPI service serves the built app directly at http://localhost:8000/ui.

## Structure

| Path | Contents |
|---|---|
| `src/api/types.ts` | API response TypeScript interfaces |
| `src/api/client.ts` | Typed HTTP client helpers |
| `src/components/` | Navigation layout, data table, drawer, assistant, and shared UI primitives |
| `src/pages/` | Buy plan, scenarios, pull-forward, capacity, forecast, network, coverage, optimizer, delay simulation, disruption drill, benchmark, export, and validation checks |
| `src/lib/` | Formatting, run selection, theme, and local delay-phrase parser |
