# VisBench

VisBench is a local-first workbench for authoring procedural visual challenges and evaluating locally hosted multimodal models. The repository keeps the Next.js app and the FastAPI backend in sibling directories. The backend hosts two independent engines: deterministic challenge generation (Engine 1) and model evaluation against standardized challenges (Engine 2).

## Run the frontend

```bash
npm install --prefix frontend
npm --prefix frontend run dev
```

Open http://localhost:3000. The frontend defaults to the explicit mock adapter; it does not claim Ollama is connected or run inference. Challenge Studio generates a deterministic PNG preview locally. Evaluation and model-comparison fixtures are labeled as examples.

## Frontend configuration

Copy `frontend/.env.example` to `frontend/.env.local` when changing the API configuration:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_USE_MOCK_API=true
```

Set `NEXT_PUBLIC_USE_MOCK_API=false` to use the FastAPI adapter. See
`backend/README.md` for backend setup and API details.

## Run the backend

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open http://localhost:8000/docs for the generated API documentation. Engine 1
routes live under `/api/v1/generate`, `/api/v1/domains`, and
`/api/v1/domains/{domain}/schema`; Engine 2 routes live under
`/api/v1/evaluations` and require a running Ollama instance for inference.

## Project layout

- `frontend/`: Next.js App Router, typed API contracts, TanStack Query hooks, mock adapter, and UI.
- `backend/`: FastAPI service hosting Engine 1 (`app/generator/`) and Engine 2 (`app/`).
- `docs/`: product and engine requirements.

## Checks

```bash
npm --prefix frontend run lint
npm --prefix frontend run build
cd backend && pytest
```
