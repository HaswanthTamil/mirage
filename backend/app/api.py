"""HTTP API for the multimodal evaluation engine."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import JSONResponse

from . import catalog, challenge_store, config, generator, repository
from .ollama import (
    OllamaClient,
    OllamaError,
    OllamaExecutionError,
    OllamaModel,
    OllamaModelNotFound,
    OllamaTimeout,
    OllamaUnavailable,
)
from .orchestrator import execute_run, prepare_run
from .reporting import (
    batch_to_api,
    build_batch_report,
    build_comparison,
    build_overview,
    build_report,
    result_to_api,
    run_to_api,
)
from .report_export import (
    attachment_headers,
    batch_export_filename,
    render_batch_markdown,
    render_run_markdown,
    run_export_filename,
)
from .schemas import EvaluationRequest, SeedRequest
from .utils import utc_now_iso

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


def _catalog_run_model(
    requested: str, installed: list[OllamaModel]
) -> tuple[OllamaModel, catalog.CatalogModel]:
    entry = catalog.resolve(requested)
    if entry is None:
        supported = ", ".join(item.display_name for item in catalog.CATALOG)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Model '{requested}' is not part of the demo catalog. "
                f"Choose one of: {supported}."
            ),
        )
    match = catalog.match_installed(entry, installed)
    if match is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Model '{entry.display_name}' is not installed in Ollama. "
                f"Pull it with `ollama pull {entry.id}` first."
            ),
        )
    return match, entry


async def _resolve_models(
    client: OllamaClient, requested: list[str]
) -> tuple[list[tuple[OllamaModel, catalog.CatalogModel]], str | None]:
    try:
        installed = await client.list_models()
    except OllamaError as exc:
        _raise_ollama(exc)
    resolved: list[tuple[OllamaModel, catalog.CatalogModel]] = []
    seen: set[str] = set()
    for name in requested:
        match, entry = _catalog_run_model(name, installed)
        if entry.id in seen:
            continue
        seen.add(entry.id)
        resolved.append((match, entry))
    if not resolved:
        raise HTTPException(status_code=400, detail="Select at least one model.")
    version = await client.version()
    return resolved, version


def _resolve_challenges(
    payload: EvaluationRequest,
) -> tuple[list[Any], str]:
    if payload.challenges:
        return payload.challenges, "user"

    challenge_store.ensure_seed_data()
    seeds = challenge_store.list_seeds()
    if payload.challenge_count:
        seeds = seeds[: payload.challenge_count]

    rendered: list[Any] = []
    for seed in seeds:
        try:
            rendered.append(
                generator.render_draft(challenge_store.seed_to_draft(seed))
            )
        except generator.GeneratorError:
            continue
    if not rendered:
        raise HTTPException(
            status_code=400,
            detail=(
                "No generated challenges are available. Add challenges to the "
                "SQLite seed store or import a standardized challenge set."
            ),
        )
    return rendered, "generated"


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
    installed: list[OllamaModel] = []
    connected = True
    version: str | None = None
    try:
        installed = await client.list_models(timeout=3.0)
        version = await client.version()
    except OllamaError:
        connected = False

    models: list[dict[str, Any]] = []
    for entry in catalog.CATALOG:
        match = catalog.match_installed(entry, installed)
        models.append(
            {
                "name": entry.id,
                "display_name": entry.display_name,
                "parameter_size": entry.parameter_size,
                "family": entry.family,
                "vision_capable": True,
                "recommended_timeout_seconds": entry.recommended_timeout_seconds,
                "installed": match is not None,
                "ollama_name": match.name if match else None,
                "digest": match.digest if match else None,
                "size": match.size if match else None,
                "source": "catalog",
            }
        )
    return {
        "models": models,
        "ollama_version": version,
        "ollama_connected": connected,
    }


@router.get("/challenges/seeds")
async def list_seeds() -> dict[str, Any]:
    challenge_store.ensure_seed_data()
    seeds = challenge_store.list_seeds()
    return {
        "seeds": [challenge_store.public_seed(seed) for seed in seeds],
        "count": len(seeds),
    }


@router.post("/challenges/seed", status_code=201)
async def seed_challenges(payload: SeedRequest) -> dict[str, Any]:
    try:
        stored = challenge_store.seed_challenges(
            payload.challenges, replace=payload.replace
        )
    except generator.GeneratorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "seeded": [challenge_store.public_seed(seed) for seed in stored],
        "count": len(stored),
    }


@router.delete("/challenges/seeds")
async def reset_seeds() -> dict[str, Any]:
    count = challenge_store.reset_to_defaults()
    return {"count": count, "reset": True}


@router.post("/challenges/generate")
async def generate_challenge(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return generator.render_draft(payload)
    except generator.GeneratorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/overview")
async def overview() -> dict[str, Any]:
    runs = repository.list_runs()
    results_by_run = {
        run["id"]: repository.get_results(run["id"]) for run in runs
    }
    return build_overview(runs, results_by_run)


@router.get("/evaluations")
async def list_evaluations(
    batch_id: str | None = Query(default=None),
) -> dict[str, Any]:
    runs = (
        repository.list_batch_runs(batch_id)
        if batch_id
        else repository.list_runs()
    )
    return {"evaluations": [run_to_api(run) for run in runs]}


@router.post("/evaluations", status_code=202)
async def start_evaluation(
    payload: EvaluationRequest,
    background_tasks: BackgroundTasks,
    client: OllamaClient = Depends(get_ollama),
) -> dict[str, Any]:
    resolved_models, version = await _resolve_models(client, payload.models)
    raw_challenges, challenges_source = _resolve_challenges(payload)

    batch_id = f"batch_{uuid.uuid4().hex[:12]}"
    batch = {
        "id": batch_id,
        "challenge_count": len(raw_challenges),
        "challenges_source": challenges_source,
        "created_at": utc_now_iso(),
    }
    repository.create_batch(batch)

    prepared: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for model, _entry in resolved_models:
        run, results = prepare_run(
            model=model.name,
            model_digest=model.digest,
            ollama_version=version,
            settings=payload.settings,
            raw_challenges=raw_challenges,
            max_image_bytes=config.settings.max_image_bytes,
            batch_id=batch_id,
        )
        prepared.append((run, results))

    for run, results in prepared:
        repository.create_run(run, results)
    for run, _results in prepared:
        background_tasks.add_task(execute_run, run["id"], client)

    return batch_to_api(batch, [run for run, _ in prepared])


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


@router.get("/evaluations/batches/{batch_id}")
async def get_batch(batch_id: str) -> dict[str, Any]:
    batch = repository.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Evaluation batch not found.")
    return batch_to_api(batch, repository.list_batch_runs(batch_id))


def _build_run_report(run_id: str) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return build_report(run, repository.get_results(run_id))


def _build_batch_report(batch_id: str) -> dict[str, Any]:
    batch = repository.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Evaluation batch not found.")
    runs = repository.list_batch_runs(batch_id)
    results_by_run = {
        run["id"]: repository.get_results(run["id"]) for run in runs
    }
    return build_batch_report(batch, runs, results_by_run)


@router.get("/evaluations/batches/{batch_id}/report")
async def get_batch_report(batch_id: str) -> dict[str, Any]:
    return _build_batch_report(batch_id)


@router.get("/evaluations/batches/{batch_id}/report.json")
async def download_batch_report_json(batch_id: str) -> JSONResponse:
    report = _build_batch_report(batch_id)
    filename = batch_export_filename(report, "json")
    return JSONResponse(
        content=report,
        headers=attachment_headers(filename),
    )


@router.get("/evaluations/batches/{batch_id}/report.md")
async def download_batch_report_markdown(batch_id: str) -> Response:
    report = _build_batch_report(batch_id)
    filename = batch_export_filename(report, "md")
    return Response(
        content=render_batch_markdown(report),
        media_type="text/markdown; charset=utf-8",
        headers=attachment_headers(filename),
    )


@router.get("/evaluations/{run_id}")
async def get_evaluation(run_id: str) -> dict[str, Any]:
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return run_to_api(run)


@router.get("/evaluations/{run_id}/report")
async def get_report(run_id: str) -> dict[str, Any]:
    return _build_run_report(run_id)


@router.get("/evaluations/{run_id}/report.json")
async def download_run_report_json(run_id: str) -> JSONResponse:
    report = _build_run_report(run_id)
    filename = run_export_filename(report, "json")
    return JSONResponse(
        content=report,
        headers=attachment_headers(filename),
    )


@router.get("/evaluations/{run_id}/report.md")
async def download_run_report_markdown(run_id: str) -> Response:
    report = _build_run_report(run_id)
    filename = run_export_filename(report, "md")
    return Response(
        content=render_run_markdown(report),
        media_type="text/markdown; charset=utf-8",
        headers=attachment_headers(filename),
    )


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
