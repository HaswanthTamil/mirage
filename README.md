# VisBench

VisBench is a local-first workspace for authoring procedural visual challenges and evaluating locally hosted multimodal models with Ollama. The repository contains a Next.js frontend and a FastAPI backend hosting two engines: deterministic challenge generation (Engine 1) and SQLite-backed evaluation (Engine 2).

New here? See [`SETUP.md`](SETUP.md) for a step-by-step fresh-machine setup and troubleshooting.

## Run everything locally

Prerequisites: Node.js, Python 3.11+, and a running Ollama at `http://localhost:11434`.

```bash
npm install --prefix frontend
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

ollama pull qwen3-vl:2b
ollama pull moondream:1.8b
ollama pull granite3.2-vision:2b

./dev.mjs
```

`dev.mjs` starts both dev servers, prefixes their logs, and stops them together on Ctrl+C.

- Frontend: <http://localhost:3000>
- Backend: <http://localhost:8000> (API docs at `/docs`)
- Override ports: `BACKEND_PORT=8001 FRONTEND_PORT=3001 ./dev.mjs`
- The frontend is pointed at the backend automatically, so no `.env.local` is required.
- If another Next.js dev server is already running for `frontend/`, stop it first; Next 16 allows one per project directory.

## Hackathon demo flow

1. Open the **Evaluations** page and select one or more of the three catalog
   models: Qwen3-VL 2B, Moondream 1.8B, Granite 3.2 Vision 2B.
2. Optionally import a standardized challenge JSON. Leave it empty to have the
   generator render bundled SQLite seed drafts on demand.
3. Click **Run models**. The backend executes runs sequentially and returns a
   batch; the combined report compares every selected model on the same
   challenges.
4. Generator drafts can also be posted to `/api/v1/challenges/seed` using the
   contract in `backend/README.md`.

A committed backup database with all 10 generated tests already seeded lives at
`backend/data/demo_seeded.db`. To use it instead of the runtime database:

```bash
cd backend
VISBENCH_DB_PATH=./data/demo_seeded.db .venv/bin/uvicorn app.main:app --reload
```

## Run one side

Frontend only:

```bash
npm install --prefix frontend
npm --prefix frontend run dev
```

Standalone, the frontend defaults to the explicit mock adapter. To use the live API, set `NEXT_PUBLIC_USE_MOCK_API=false` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1` in `frontend/.env.local` (copy `frontend/.env.example`).

Backend only:

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload
```

Configuration is documented in `backend/README.md`; start from `backend/.env.example`. Engine 1's canonical generation routes are `/api/v1/generate`, `/api/v1/domains`, and `/api/v1/domains/{domain}/schema`.

## Project layout

- `frontend/`: Next.js App Router, typed API contracts, TanStack Query hooks, mock adapter, and UI.
- `backend/`: FastAPI service hosting Engine 1 (`app/generator/`) and Engine 2 (evaluation, SQLite persistence, demo challenges, and tests).
- `docs/`: product and engine requirements.
- `dev.mjs`: launcher for both dev servers.

## Checks

```bash
backend/scripts/test.sh
npm --prefix frontend run lint
npm --prefix frontend run build
cd backend && pytest
```
