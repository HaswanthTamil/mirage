# VisBench Backend

A local FastAPI service hosting two independent engines:

- **Engine 1 — challenge generation** (`app/generator/`): deterministic,
  non-AI procedural rendering of chart, OCR, object, spatial, and pattern
  challenges as canonical 1024×1024 PNGs.
- **Engine 2 — multimodal evaluation** (`app/`): evaluates installed Ollama
  vision models against standardized image challenges using deterministic
  scoring and SQLite persistence.

This is a hackathon MVP. The demo catalog exposes exactly three local vision
models, and the bundled generator seeds can be rendered on demand.

There are no external AI dependencies for generation, and no persistent storage
for challenges: Engine 1 renders in memory and returns the image in the response.

## Engine 2: what it does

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

Requires Python 3.11+. Engine 2 also requires a running Ollama at
`http://localhost:11434`; Engine 1 works without Ollama.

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

## Engine 1: visual challenge generation

Engine 1 needs no Ollama. It validates a domain-specific payload, renders it
deterministically, and returns a canonical image with the question and answer.
The same seed, domain data, difficulty, and renderer version always produce the
same PNG bytes.

Domains: `chart_reasoning`, `ocr`, `object_recognition`, `spatial_reasoning`,
`pattern_recognition`.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/generate` | Generate a challenge (canonical response) |
| `POST` | `/challenges/standardized` | Generate a challenge and echo the validated `visual_data` |
| `GET` | `/domains` | List domains and renderer versions |
| `GET` | `/domains/{domain}/schema` | JSON Schema for that domain's `visual_data` |

Example request:

```json
{
  "domain": "ocr",
  "difficulty": "easy",
  "question": "What text is shown?",
  "answer": "HELLO",
  "answer_type": "string",
  "visual_data": { "text": "HELLO", "font_size": 48 }
}
```

The canonical response contains `image` (`data` as base64 PNG, `format`,
`width`, `height`, `color_mode`, `dpi`), `question`, `answer`, `answer_type`,
`difficulty`, and `domain`. Images are 1024×1024 RGB PNGs at 96 DPI with no
transparency and no silent cropping.

Errors: `400` invalid common request fields, `404` unsupported domain, `422`
invalid domain data or unrenderable input, `413` oversized payload, and `500`
internal failure. The service renders in memory, bounds concurrent renders, and
stores nothing.

## Configuration

All settings are environment variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `VISBENCH_OLLAMA_URL` | `http://localhost:11434` | Ollama base URL |
| `VISBENCH_DB_PATH` | `backend/data/evaluations.db` | SQLite database path |
| `VISBENCH_MAX_IMAGE_MB` | `12` | Max decoded image size |
| `VISBENCH_MAX_OUTPUT_TOKENS` | `128` | `num_predict` cap for each answer |
| `VISBENCH_NUM_THREADS` | `0` | Pin Ollama CPU threads; `0` uses Ollama's own detection |
| `VISBENCH_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed browser origins |
| `VISBENCH_VISION_MODELS` | empty | Legacy extra names for name-based vision detection |
| `VISBENCH_VISION_PATTERNS` | built-in | Legacy regex overrides for vision detection |
| `VISBENCH_MAX_CONCURRENT_RENDERS` | `4` | Engine 1 concurrent render limit |
| `VISBENCH_RENDER_TIMEOUT_SECONDS` | `20` | Engine 1 per-request render timeout |
| `VISBENCH_MAX_REQUEST_BYTES` | `2097152` | Engine 1 request body limit (2 MiB) |

The demo API only accepts the three catalog models in `app/catalog.py`; the
legacy vision-detection settings remain for compatibility but do not expand the
catalog.

## Engine 2 API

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

### Seeded backup database

`data/demo_seeded.db` is a committed SQLite backup containing the 10 bundled
generator drafts and no runs. Use it when you do not want to seed at runtime:

```bash
cd backend
VISBENCH_DB_PATH=./data/demo_seeded.db .venv/bin/uvicorn app.main:app --reload
```

Rebuild it at any time; the script validates all 10 seeds and renders each one:

```bash
.venv/bin/python scripts/seed_db.py            # write data/demo_seeded.db
.venv/bin/python scripts/seed_db.py --replace  # discard existing seeds first
```

The app's normal runtime database remains `data/evaluations.db` and is not
tracked by git.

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

- Engine 1 renderer determinism, canonical PNG normalization, schemas, and API
  error/status contracts;
- Engine 2 deterministic normalization, scoring, and aggregation;
- request/challenge validation and fingerprint stability;
- SQLite persistence, filtering, and JSON decoding;
- report/overview/comparison projections;
- orchestration happy paths, invalid challenges, inference failures, retries,
  cancellation, and unexpected errors;
- configuration parsing and API error mapping;
- demo-challenge generation and determinism;
- combined-app routing that keeps both engines' error contracts intact.

Layout:

```text
backend/
├── app/
│   ├── main.py          # Combined FastAPI app, CORS, lifespan
│   ├── generator/       # Engine 1: deterministic challenge generation
│   │   ├── api/         # generation endpoints and 400 validation contract
│   │   ├── renderers/   # chart, OCR, object, spatial, pattern renderers
│   │   ├── schemas/     # common and domain-specific visual_data validation
│   │   ├── core/        # registry, normalization, errors, PNG verification
│   │   ├── services/    # challenge assembly
│   │   ├── drafts.py    # draft renderer used by the Engine 2 seed workflow
│   │   └── config.py    # render limits and timeouts
│   ├── api.py           # Engine 2 HTTP endpoints, batches, seed routes
│   ├── catalog.py       # restricted three-model demo catalog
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
│   ├── config.py        # Engine 2 environment configuration
│   └── constants.py     # domains, difficulties, prompt template
├── scripts/
│   ├── make_demo_challenges.py
│   ├── seed_db.py       # build data/demo_seeded.db with 10 drafts
│   └── test.sh
├── tests/
│   ├── generator/       # Engine 1 tests
│   ├── test_batch_api.py
│   ├── test_catalog.py
│   ├── test_challenge_store.py
│   ├── test_generator.py
│   └── test_combined_app.py
├── requirements.txt
└── .env.example
```

See `docs/visual_challenge_generator_prd.md` for Engine 1 requirements,
`docs/multimodal_evaluation_engine_prd.md` for Engine 2 requirements, and
`frontend/lib/api/types.ts` for the frontend contract.
