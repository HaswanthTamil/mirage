"""HTTP API for deterministic challenge generation."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import Any

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from ..config import SETTINGS
from ..core.errors import RenderTimeoutError
from ..core.registry import (
    get_domain,
    input_json_schema,
    list_domains,
)
from ..schemas.common import (
    ChallengeRequest,
    ChallengeResponse,
    CompatibleChallengeResponse,
)
from ..services.challenge_builder import build_challenge
from .routing import GeneratorAPIRoute

router = APIRouter(
    prefix="/api/v1",
    tags=["generation"],
    route_class=GeneratorAPIRoute,
)


async def _generate(
    payload: ChallengeRequest,
    request: Request,
    *,
    include_visual_data: bool,
) -> ChallengeResponse | CompatibleChallengeResponse:
    semaphore: asyncio.Semaphore | None = getattr(
        request.app.state, "render_semaphore", None
    )
    if semaphore is None:  # pragma: no cover - lifespan always creates it
        semaphore = asyncio.Semaphore(1)

    task = run_in_threadpool(
        partial(
            build_challenge,
            payload,
            include_visual_data=include_visual_data,
        )
    )
    try:
        async with semaphore:
            return await asyncio.wait_for(
                task,
                timeout=SETTINGS.render_timeout_seconds,
            )
    except asyncio.TimeoutError as exc:
        raise RenderTimeoutError() from exc


@router.post(
    "/generate",
    response_model=ChallengeResponse,
    summary="Generate a standardized visual challenge",
)
async def generate_challenge(
    payload: ChallengeRequest,
    request: Request,
) -> ChallengeResponse:
    result = await _generate(payload, request, include_visual_data=False)
    assert isinstance(result, ChallengeResponse)
    return result


@router.post(
    "/challenges/standardized",
    response_model=CompatibleChallengeResponse,
    summary="Generate a challenge and echo the validated visual_data",
)
async def generate_challenge_compatible(
    payload: ChallengeRequest,
    request: Request,
) -> CompatibleChallengeResponse:
    result = await _generate(payload, request, include_visual_data=True)
    assert isinstance(result, CompatibleChallengeResponse)
    return result


@router.get("/domains", summary="List supported visual domains")
def domains() -> dict[str, Any]:
    return {
        "domains": [
            {
                "id": registration.id,
                "name": registration.name,
                "description": registration.description,
                "schema_url": f"/api/v1/domains/{registration.id}/schema",
                "renderer_version": registration.renderer_version,
            }
            for registration in list_domains()
        ]
    }


@router.get(
    "/domains/{domain}/schema",
    summary="Read the accepted visual_data schema for a domain",
)
def domain_schema(domain: str) -> dict[str, Any]:
    registration = get_domain(domain)
    return {
        "domain": registration.id,
        "name": registration.name,
        "description": registration.description,
        "renderer_version": registration.renderer_version,
        "schema": input_json_schema(domain),
    }
