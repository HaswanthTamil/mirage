"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .api import router
from .db import init_db
from .ollama import OllamaClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    client = OllamaClient(config.settings.ollama_base_url)
    app.state.ollama = client
    logger.info("Evaluation engine ready; database at %s", config.settings.db_path)
    try:
        yield
    finally:
        await client.close()


app = FastAPI(
    title="VisBench Multimodal Evaluation Engine",
    version="0.1.0",
    description=(
        "Local benchmark execution and deterministic scoring for Ollama "
        "vision models."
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

app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "service": "VisBench Multimodal Evaluation Engine",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
