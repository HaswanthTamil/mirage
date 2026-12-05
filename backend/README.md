# Backend scaffold boundary

This directory is reserved for the FastAPI implementation of Engine 1 (challenge generation) and Engine 2 (multimodal evaluation). The current deliverable is the frontend only; no backend behavior is mocked as a live service.

Planned module layout:

```text
backend/
├── app/
│   ├── main.py
│   ├── api/
│   ├── schemas/
│   ├── generator/
│   │   ├── renderers/
│   │   ├── normalizer.py
│   │   └── registry.py
│   ├── evaluator/
│   │   ├── ollama.py
│   │   ├── normalizer.py
│   │   ├── scoring.py
│   │   ├── aggregation.py
│   │   └── orchestrator.py
│   ├── storage/
│   └── config.py
└── tests/
```

See `docs/visual_challenge_generator_prd.md` and `docs/multimodal_evaluation_engine_prd.md` for the intended contracts and acceptance criteria.
