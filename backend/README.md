# VisBench Multimodal Evaluation Engine (Engine 2)

A small, local FastAPI + SQLite backend that evaluates installed Ollama vision
models against standardized image challenges. It is deterministic, sequential,
and has no external AI dependencies: Ollama is the only model provider.

This is a hackathon MVP. The demo catalog exposes exactly three local vision
models, and the included generator can render stored challenge drafts on demand.

## What it does

- Restricts evaluations to the demo catalog: Qwen3-VL 2B, Moondream 1.8B, and
  Granite 3.2 Vision 2B.
- Resolves user-facing names to the installed Ollama tag and reports catalog
  availability even when Ollama is offline.
- Accepts one or more models per request and creates a shared evaluation batch.
- Uses imported standardized challenges when supplied, otherwise renders stored
  generator drafts from SQLite at run time.
- Runs one challenge at a time, storing every result in SQLite.
- Normalizes responses by answer type and scores them deterministically.
- Aggregates micro accuracy (correct / evaluated) and macro accuracy (mean of
  tested domain accuracies).
- Reports per-domain, per-difficulty, heatmap, latency, and per-challenge detail.
- Supports retrying failed inference requests, comparing completed runs, and
  resuming inspection of partial/failed runs.

## Quick start

Requires Python 3.11+ and a running Ollama at `http://localhost:11434`.

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # optional; defaults are fine
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Pull the demo models (only the ones you want to evaluate):

```bash
ollama pull qwen3-vl:2b
ollama pull moondream:1.8b
ollama pull granite3.2-vision:2b
```

Alternatively regenerate the deterministic demo challenge file (10 challenges
covering every domain, difficulty, and answer type) for a manual import:

```bash
.venv/bin/python scripts/make_demo_challenges.py
# -> backend/data/demo_challenges.json
```

Then point the frontend at the live API:

```bash
cd ../frontend
NEXT_PUBLIC_USE_MOCK_API=false NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npm run dev
```

Open `http://localhost:3000`, choose one or more installed catalog models, and
optionally import a standardized challenge set. With no import, the backend
renders the bundled SQLite seeds on demand. The combined batch report compares
every selected model on the same challenges.

## Configuration

All settings are environment variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `VISBENCH_OLLAMA_URL` | `http://localhost:11434` | Ollama base URL |
| `VISBENCH_DB_PATH` | `backend/data/evaluations.db` | SQLite database path |
| `VISBENCH_MAX_IMAGE_MB` | `12` | Max decoded image size |
| `VISBENCH_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed browser origins |
| `VISBENCH_VISION_MODELS` | empty | Legacy extra names for name-based vision detection |
| `VISBENCH_VISION_PATTERNS` | built-in | Legacy regex overrides for vision detection |

The demo API only accepts the three catalog models in `app/catalog.py`; the
legacy vision-detection settings remain for compatibility but do not expand the
catalog.

## API

Base path: `/api/v1`

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Ollama reachability and model count |
| `GET` | `/models` | Demo catalog with installation state |
| `GET` | `/overview` | Dashboard metrics and recent activity |
| `GET` | `/challenges/seeds` | Stored generator drafts |
| `POST` | `/challenges/seed` | Store/upsert generator drafts (201) |
| `DELETE` | `/challenges/seeds` | Reset the store to bundled defaults |
| `POST` | `/challenges/generate` | Render one draft into a standardized challenge |
| `GET` | `/evaluations` | List runs (`{ "evaluations": [...] }`) |
| `POST` | `/evaluations` | Validate, queue, and execute a batch (202) |
| `GET` | `/evaluations/batches/{id}` | Batch status and member runs |
| `GET` | `/evaluations/batches/{id}/report` | Combined batch reports |
| `GET` | `/evaluations/{id}` | Run status/progress |
| `GET` | `/evaluations/{id}/report` | Full report for completed challenges |
| `GET` | `/evaluations/{id}/results` | Per-challenge results |
| `POST` | `/evaluations/{id}/retry` | Retry failed inference requests |
| `GET` | `/evaluations/compare` | Completed runs and disagreements |

Interactive docs are available at `http://localhost:8000/docs`.

### Request shape

```json
{
  "models": ["qwen3-vl:2b", "moondream:1.8b"],
  "settings": { "temperature": 0, "timeout_seconds": 120, "concurrency": 1 },
  "challenge_count": 10
}
```

Pass `"challenges": [...]` to use imported test cases instead of generated
seeds. `challenge_count` is optional and defaults to every stored seed. A
single-model legacy client may still send `"model": "..."`, which is folded into
`models`.

```json
{
  "image": {
    "data": "<base64 PNG>",
    "format": "png",
    "width": 1024,
    "height": 1024,
    "color_mode": "RGB",
    "dpi": 96
  },
  "question": "Which category has the highest sales?",
  "answer": "Beta",
  "answer_type": "string",
  "difficulty": "easy",
  "domain": "chart_reasoning",
  "visual_data": {}
}
```

Only sequential execution (`concurrency: 1`) is supported. Images must be base64
PNG, RGB, at most 4096 px per side, and within the configured size limit.

### Seeding generator drafts

`POST /challenges/seed` accepts the generator input contract and stores only the
draft; images are rendered deterministically when a run needs them.

```json
{
  "challenges": [
    {
      "domain": "ocr",
      "difficulty": "easy",
      "question": "What is the reference code?",
      "answer": "INV-2841",
      "answer_type": "string",
      "visual_data": { "text": "INV-2841", "font_size": 64 }
    }
  ],
  "replace": false
}
```

The bundled defaults live in `data/seed_challenges.json` and are loaded lazily
the first time an evaluation needs generated challenges.

## Scoring

Scoring is deterministic and never uses a model as a judge:

- **string** — case/whitespace-insensitive exact match, or the expected answer
  appears as a whole word inside the response. The full response is stored.
- **integer** — the response must contain exactly one integer candidate.
  Decimals, codes, empty responses, and multiple candidates are unscorable.
- **boolean** — accepts `true/false` and `yes/no`, including common framing such
  as "The answer is yes." Conflicting or vague statements are unscorable.

Unscorable model responses are recorded as `model_answer_failure` and count as
incorrect (the model answered, but not in a scoreable form). Invalid challenges
and inference errors are `infrastructure_failure` and are excluded from accuracy
denominators. They still count against run completeness, so a run with any
failure is `partial` (or `failed` if nothing was evaluated).

Headline accuracy is **macro accuracy**: the mean of non-empty domain
accuracies. This keeps a run with an uneven domain mix from being dominated by
whichever domain has the most challenges.

## Development

```bash
cd backend
scripts/test.sh                 # compile + full suite
scripts/test.sh -v              # verbose
scripts/test.sh tests/test_api.py -k retry
```

`scripts/test.sh` uses `.venv/bin/python` when available, otherwise `python3`
(override with `PYTHON=...`).

The suite uses `tests/mock_data.py` for fully-populated run/result records and a
fake Ollama client, so it never needs the network or a running model. Coverage
includes:

- deterministic normalization, scoring, and aggregation;
- request/challenge validation and fingerprint stability;
- SQLite persistence, filtering, and JSON decoding;
- report/overview/comparison projections;
- orchestration happy paths, invalid challenges, inference failures, retries,
  cancellation, and unexpected errors;
- configuration parsing and API error mapping;
- demo-challenge generation and determinism;
- end-to-end API flows through `TestClient`.

Layout:

```text
backend/
├── app/
│   ├── main.py          # FastAPI app, CORS, lifespan
│   ├── api.py           # HTTP endpoints, batches, seed routes
│   ├── catalog.py       # restricted three-model demo catalog
│   ├── generator.py     # deterministic draft renderer
│   ├── challenge_store.py # SQLite challenge seed store
│   ├── orchestrator.py  # run preparation, execution, retries
│   ├── ollama.py        # async Ollama client
│   ├── normalization.py # type-aware response normalization
│   ├── scoring.py       # deterministic comparator
│   ├── aggregation.py   # domain/difficulty/latency aggregation
│   ├── reporting.py     # API projections
│   ├── repository.py    # SQLite CRUD
│   ├── schemas.py       # request validation and fingerprints
│   ├── db.py            # schema and connections
│   ├── config.py        # environment configuration
│   └── constants.py     # domains, difficulties, prompt template
├── scripts/
│   ├── make_demo_challenges.py
│   └── test.sh
├── tests/
├── requirements.txt
└── .env.example
```

See `docs/multimodal_evaluation_engine_prd.md` for the original requirements and
`frontend/lib/api/types.ts` for the frontend contract this API fulfills.
