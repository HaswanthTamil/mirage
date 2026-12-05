"""FastAPI application entry point for Engine 1."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .api.routes import router
from .config import SETTINGS
from .core.errors import ChallengeError, PayloadTooLargeError

logger = logging.getLogger("visbench.generator")


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.render_semaphore = asyncio.Semaphore(
        SETTINGS.max_concurrent_renders
    )
    yield


app = FastAPI(
    title="VisBench Visual Challenge Generator",
    version=__version__,
    description=(
        "Deterministic, procedural rendering engine for user-authored visual "
        "challenges. No AI model calls are made."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(SETTINGS.cors_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            declared = int(content_length)
        except ValueError:
            declared = 0
        if declared > SETTINGS.max_request_bytes:
            error = PayloadTooLargeError(
                f"The request payload exceeds {SETTINGS.max_request_bytes} bytes."
            )
            return error_response(error.status_code, error.code, error.message)
    return await call_next(request)


@app.exception_handler(ChallengeError)
async def challenge_error_handler(
    request: Request,
    exc: ChallengeError,
) -> JSONResponse:
    return error_response(
        exc.status_code,
        exc.code,
        exc.message,
        exc.details,
    )


@app.exception_handler(RequestValidationError)
async def request_validation_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    details: list[dict[str, Any]] = []
    for item in exc.errors():
        context = item.get("ctx") or {}
        safe_context = {
            key: value if isinstance(value, (str, int, float, bool)) else str(value)
            for key, value in context.items()
        }
        details.append(
            {
                "loc": [str(part) for part in item.get("loc", ())],
                "msg": item.get("msg", "Invalid value"),
                "type": item.get("type", "value_error"),
                **({"ctx": safe_context} if safe_context else {}),
            }
        )
    return error_response(
        400,
        "INVALID_REQUEST",
        "The request fields are invalid.",
        details,
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
    return error_response(
        exc.status_code,
        code,
        str(exc.detail),
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception("Unhandled generation error", exc_info=exc)
    return error_response(
        500,
        "INTERNAL_ERROR",
        "An unexpected internal error occurred.",
    )


app.include_router(router)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "service": "visual-challenge-generator",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }
