"""HTTP API for the multimodal evaluation engine."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request

from . import config, repository
from .ollama import (
    OllamaClient,
    OllamaError,
    OllamaExecutionError,
    OllamaModel,
    OllamaModelNotFound,
    OllamaTimeout,
    OllamaUnavailable,
    is_vision_capable,
)
from .orchestrator import execute_run, prepare_run
from .reporting import build_comparison, build_overview, build_report, result_to_api, run_to_api
from .schemas import EvaluationRequest

router = APIRouter()


def get_ollama(request: Request) -> OllamaClient:
    return request.app.state.ollama


def _raise_ollama(exc: OllamaError) -> None:
    if isinstance(exc, OllamaTimeout):
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    if isinstance(exc, OllamaUnavailable):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if isinstance(exc, OllamaModelNotFound):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if isinstance(exc, OllamaExecutionError):
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    raise HTTPException(status_code=502, detail="Ollama request failed.") from exc


def _resolve_model(requested: str, models: list[OllamaModel]) -> OllamaModel | None:
    for model in models:
        if model.name == requested:
            return model
    base = requested.split(":", 1)[0]
    candidates = [model for model in models if model.name.split(":", 1)[0] == base]
    if len(candidates) == 1:
        return candidates[0]
    return None


@router.get("/health")
async def health(client: OllamaClient = Depends(get_ollama)) -> dict[str, Any]:
    try:
        models = await client.list_models(timeout=3.0)
    except OllamaError as exc:
        return {
            "status": "disconnected",
            "connected": False,
            "detail": str(exc),
            "model_count": 0,
        }
    version = await client.version()
    return {
        "status": "connected",
        "connected": True,
        "detail": "Ollama is reachable.",
        "ollama_version": version,
        "model_count": len(models),
    }


@router.get("/models")
async def list_models(
    client: OllamaClient = Depends(get_ollama),
) -> dict[str, Any]:
    try:
        models = await client.list_models()
    except OllamaError as exc:
        _raise_ollama(exc)
    version = await client.version()
    return {
        "models": [
            {
                "name": model.name,
                "digest": model.digest,
                "vision_capable": is_vision_capable(model.name),
                "source": "live",
                "size": model.size,
            }
            for model in models
        ],
        "ollama_version": version,
    }


@router.get("/overview")
async def overview() -> dict[str, Any]:
    runs = repository.list_runs()
    results_by_run = {
        run["id"]: repository.get_results(run["id"]) for run in runs
    }
    return build_overview(runs, results_by_run)


@router.get("/evaluations")
async def list_evaluations() -> dict[str, Any]:
    runs = repository.list_runs()
    return {"evaluations": [run_to_api(run) for run in runs]}


@router.post("/evaluations", status_code=202)
async def start_evaluation(
    payload: EvaluationRequest,
    background_tasks: BackgroundTasks,
    client: OllamaClient = Depends(get_ollama),
) -> dict[str, Any]:
    try:
        models = await client.list_models()
    except OllamaError as exc:
        _raise_ollama(exc)

    model = _resolve_model(payload.model, models)
    if model is None:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{payload.model}' is not installed in Ollama.",
        )
    if not is_vision_capable(model.name):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Model '{model.name}' is not recognized as vision-capable. "
                "Add it to VISBENCH_VISION_MODELS if this is a false negative."
            ),
        )

    version = await client.version()
    run, results = prepare_run(
        model=model.name,
        model_digest=model.digest,
        ollama_version=version,
        settings=payload.settings,
        raw_challenges=payload.challenges,
        max_image_bytes=config.settings.max_image_bytes,
    )
    repository.create_run(run, results)
    background_tasks.add_task(execute_run, run["id"], client)
    return run_to_api(run)


@router.get("/evaluations/compare")
async def compare_evaluations(
    run_a: str | None = Query(default=None),
    run_b: str | None = Query(default=None),
) -> dict[str, Any]:
    runs = repository.list_runs()
    completed = [run for run in runs if run["status"] == "completed"]
    results_by_run = {
        run["id"]: repository.get_results(run["id"]) for run in completed
    }
    return build_comparison(runs, results_by_run, run_a=run_a, run_b=run_b)


@router.get("/evaluations/{run_id}")
async def get_evaluation(run_id: str) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return run_to_api(run)


@router.get("/evaluations/{run_id}/report")
async def get_report(run_id: str) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return build_report(run, repository.get_results(run_id))


@router.get("/evaluations/{run_id}/results")
async def get_results(run_id: str) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return {
        "results": [
            result_to_api(result)
            for result in repository.get_results(run_id)
            if result.get("status") != "pending"
        ]
    }


@router.post("/evaluations/{run_id}/retry", status_code=202)
async def retry_evaluation(
    run_id: str,
    background_tasks: BackgroundTasks,
    client: OllamaClient = Depends(get_ollama),
) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    if run["status"] in ("queued", "running"):
        raise HTTPException(
            status_code=409, detail="This evaluation run is already in progress."
        )
    retryable = repository.get_retryable_results(run_id)
    if not retryable:
        raise HTTPException(
            status_code=400,
            detail="This run has no failed inference requests to retry.",
        )
    repository.update_run(
        run_id,
        status="queued",
        finished_at=None,
        duration_ms=None,
        error_message=None,
    )
    background_tasks.add_task(execute_run, run_id, client, retry_only=True)
    updated = repository.get_run(run_id)
    return run_to_api(updated or run)
