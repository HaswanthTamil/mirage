# VisBench Backend

A local FastAPI service hosting two independent engines:

- **Engine 1 — challenge generation** (`app/generator/`): deterministic,
  non-AI procedural rendering of chart, OCR, object, spatial, and pattern
  challenges as canonical 1024×1024 PNGs.
- **Engine 2 — multimodal evaluation** (`app/`): evaluates installed Ollama
  vision models against standardized image challenges using deterministic
  scoring and SQLite persistence.

There are no external AI dependencies for generation, and no persistent storage
for challenges: Engine 1 renders in memory and returns the image in the response.

## Engine 2: what it does

- Discovers installed models and vision capability from a local Ollama instance.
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

Generate a deterministic demo challenge set (10 challenges covering every
domain, difficulty, and answer type):

```bash
.venv/bin/python scripts/make_demo_challenges.py
# -> backend/data/demo_challenges.json
```

Then point the frontend at the live API:

```bash
cd ../frontend
NEXT_PUBLIC_USE_MOCK_API=false NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npm run dev
```

Open `http://localhost:3000`, import `backend/data/demo_challenges.json`, and
start an evaluation with any installed vision model.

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
| `POST` | `/challenges/generate` | Same output plus `visual_data` for the frontend adapter |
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
| `VISBENCH_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed browser origins |
| `VISBENCH_VISION_MODELS` | empty | Extra model names treated as vision-capable |
| `VISBENCH_VISION_PATTERNS` | built-in | Regex overrides for vision detection |
| `VISBENCH_MAX_CONCURRENT_RENDERS` | `4` | Engine 1 concurrent render limit |
| `VISBENCH_RENDER_TIMEOUT_SECONDS` | `20` | Engine 1 per-request render timeout |
| `VISBENCH_MAX_REQUEST_BYTES` | `2097152` | Engine 1 request body limit (2 MiB) |

Vision capability is inferred from model names (for example `llava`,
`qwen2.5vl`, `moondream`, `gemma3`). Add unusual model names to
`VISBENCH_VISION_MODELS` if they are not detected.

## Engine 2 API

Base path: `/api/v1`

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Ollama reachability and model count |
| `GET` | `/models` | Installed models with `vision_capable` |
| `GET` | `/overview` | Dashboard metrics and recent activity |
| `GET` | `/evaluations` | List runs (`{ "evaluations": [...] }`) |
| `POST` | `/evaluations` | Validate, queue, and execute a run (202) |
| `GET` | `/evaluations/{id}` | Run status/progress |
| `GET` | `/evaluations/{id}/report` | Full report for completed challenges |
| `GET` | `/evaluations/{id}/results` | Per-challenge results |
| `POST` | `/evaluations/{id}/retry` | Retry failed inference requests |
| `GET` | `/evaluations/compare` | Completed runs and disagreements |

Interactive docs are available at `http://localhost:8000/docs`.

### Request shape

```json
{
  "model": "llava:latest",
  "settings": { "temperature": 0, "timeout_seconds": 120, "concurrency": 1 },
  "challenges": [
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
  ]
}
```

Only sequential execution (`concurrency: 1`) is supported. Images must be base64
PNG, RGB, at most 4096 px per side, and within the configured size limit.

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
│   │   └── config.py    # render limits and timeouts
│   ├── api.py           # Engine 2 HTTP endpoints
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
│   └── test.sh
├── tests/
│   ├── generator/       # Engine 1 tests
│   └── test_combined_app.py
├── requirements.txt
└── .env.example
```

See `docs/visual_challenge_generator_prd.md` for Engine 1 requirements,
`docs/multimodal_evaluation_engine_prd.md` for Engine 2 requirements, and
`frontend/lib/api/types.ts` for the frontend contract.
