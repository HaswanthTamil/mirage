# VisBench

VisBench is a local-first frontend scaffold for authoring procedural visual challenges and evaluating locally hosted multimodal models. The repository keeps the Next.js app and the planned FastAPI service in sibling directories.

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

Set `NEXT_PUBLIC_USE_MOCK_API=false` to use the FastAPI adapter. Engine 1 is
implemented in `backend/`; see `backend/README.md` for setup and API details.

## Run the backend

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open http://localhost:8000/docs for the generated API documentation.

## Project layout

- `frontend/`: Next.js App Router, typed API contracts, TanStack Query hooks, mock adapter, and UI.
- `backend/`: FastAPI implementation of Engine 1 (deterministic challenge generation).
- `docs/`: product and engine requirements.

## Checks

```bash
npm --prefix frontend run lint
npm --prefix frontend run build
cd backend && pytest
```
