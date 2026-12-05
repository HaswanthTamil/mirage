"""FastAPI application entrypoint hosting both VisBench engines."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config
from .api import router as evaluation_router
from .db import init_db
from .generator.api.routes import router as generator_router
from .generator.config import SETTINGS as GENERATOR_SETTINGS
from .generator.core.errors import ChallengeError, PayloadTooLargeError
from .ollama import OllamaClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

GENERATOR_POST_PATHS = frozenset(
    {
        "/api/v1/generate",
        "/api/v1/challenges/standardized",
    }
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    client = OllamaClient(config.settings.ollama_base_url)
    app.state.ollama = client
    app.state.render_semaphore = asyncio.Semaphore(
        GENERATOR_SETTINGS.max_concurrent_renders
    )
    logger.info(
        "VisBench backend ready; database at %s", config.settings.db_path
    )
    try:
        yield
    finally:
        await client.close()


app = FastAPI(
    title="VisBench Backend",
    version="1.0.0",
    description=(
        "Local backend hosting two independent engines: deterministic visual "
        "challenge generation (Engine 1) and multimodal model evaluation "
        "against standardized challenges (Engine 2)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.settings.cors_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def limit_generator_payload(request: Request, call_next):
    """Bound Engine 1 request bodies without limiting Engine 2 image imports."""

    if request.method == "POST" and request.url.path in GENERATOR_POST_PATHS:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared = int(content_length)
            except ValueError:
                declared = 0
            if declared > GENERATOR_SETTINGS.max_request_bytes:
                error = PayloadTooLargeError(
                    "The request payload exceeds "
                    f"{GENERATOR_SETTINGS.max_request_bytes} bytes."
                )
                return JSONResponse(
                    status_code=error.status_code,
                    content={
                        "error": {
                            "code": error.code,
                            "message": error.message,
                        }
                    },
                )
    return await call_next(request)


@app.exception_handler(ChallengeError)
async def challenge_error_handler(
    request: Request,
    exc: ChallengeError,
) -> JSONResponse:
    """Return Engine 1's documented error contract."""

    error: dict[str, Any] = {"code": exc.code, "message": exc.message}
    if exc.details:
        error["details"] = exc.details
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error},
    )


# Engine 2 (evaluation) keeps FastAPI's default validation and HTTP error
# responses; Engine 1 scopes its 400 contract through generator route classes.
app.include_router(evaluation_router, prefix="/api/v1")
app.include_router(generator_router)


@app.get("/")
async def root() -> dict[str, Any]:
    return {
        "service": "VisBench Backend",
        "engines": ["challenge-generation", "evaluation"],
        "docs": "/docs",
        "health": "/api/v1/health",
    }
