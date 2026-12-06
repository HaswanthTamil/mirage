"""Thin async wrapper around the local Ollama REST API."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from . import config
from .constants import PROMPT_TEMPLATE


class OllamaError(Exception):
    """Base class for safe, user-facing Ollama errors."""


class OllamaUnavailable(OllamaError):
    pass


class OllamaTimeout(OllamaError):
    pass


class OllamaModelNotFound(OllamaError):
    pass


class OllamaExecutionError(OllamaError):
    pass


@dataclass(frozen=True)
class OllamaModel:
    name: str
    model: str = ""
    digest: str | None = None
    size: int | None = None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChatResult:
    content: str
    latency_ms: float
    metadata: dict[str, Any]


def build_prompt(question: str) -> str:
    return PROMPT_TEMPLATE.format(question=question.strip())


def is_vision_capable(model_name: str) -> bool:
    normalized = model_name.strip().lower()
    base = normalized.split(":", 1)[0]
    for allowed in config.settings.vision_allowlist:
        allowed_name = allowed.strip().lower()
        if not allowed_name:
            continue
        if (
            normalized == allowed_name
            or base == allowed_name
            or normalized.startswith(f"{allowed_name}:")
        ):
            return True
    for pattern in config.settings.vision_patterns:
        try:
            if re.search(pattern, normalized):
                return True
        except re.error:
            continue
    return False


def _safe_error_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    # Never echo image-sized Base64 blobs back to a client.
    cleaned = re.sub(r"[A-Za-z0-9+/]{200,}={0,2}", "[redacted]", cleaned)
    return cleaned[:300] or "Ollama returned an unspecified error."


def _milliseconds(value: Any) -> float | None:
    if not isinstance(value, (int, float)):
        return None
    return round(float(value) / 1_000_000, 1)


class OllamaClient:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or config.settings.ollama_base_url).rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            transport=transport,
            timeout=httpx.Timeout(10.0, connect=5.0),
        )

    @staticmethod
    def _options(temperature: float) -> dict[str, Any]:
        options: dict[str, Any] = {
            "temperature": temperature,
            "num_predict": config.settings.max_output_tokens,
        }
        if config.settings.num_threads > 0:
            options["num_thread"] = config.settings.num_threads
        return options

    async def close(self) -> None:
        await self._client.aclose()

    async def list_models(self, timeout: float = 10.0) -> list[OllamaModel]:
        try:
            response = await self._client.get("/api/tags", timeout=timeout)
        except httpx.TimeoutException as exc:
            raise OllamaTimeout(
                "Ollama did not respond while listing installed models."
            ) from exc
        except (httpx.HTTPError, OSError) as exc:
            raise OllamaUnavailable(
                "Ollama is not reachable at the configured endpoint."
            ) from exc
        if response.status_code != 200:
            raise OllamaExecutionError(
                f"Ollama model discovery failed: {_safe_error_text(response.text)}"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise OllamaExecutionError(
                "Ollama returned an invalid model discovery response."
            ) from exc
        models: list[OllamaModel] = []
        seen: set[str] = set()
        for item in payload.get("models", []):
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("model")
            if not isinstance(name, str) or not name or name in seen:
                continue
            seen.add(name)
            models.append(
                OllamaModel(
                    name=name,
                    model=str(item.get("model") or name),
                    digest=item.get("digest"),
                    size=item.get("size"),
                    details=item.get("details") if isinstance(item.get("details"), dict) else {},
                )
            )
        return models

    async def version(self, timeout: float = 3.0) -> str | None:
        try:
            response = await self._client.get("/api/version", timeout=timeout)
        except (httpx.HTTPError, OSError):
            return None
        if response.status_code != 200:
            return None
        try:
            payload = response.json()
        except ValueError:
            return None
        version = payload.get("version")
        return str(version) if version else None

    async def chat(
        self,
        *,
        model: str,
        image_base64: str,
        question: str,
        temperature: float,
        timeout_seconds: float,
    ) -> ChatResult:
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": build_prompt(question),
                    "images": [image_base64],
                }
            ],
            "stream": False,
            # Disable chain-of-thought where supported so answers stay short.
            "think": False,
            "options": self._options(temperature),
        }
        started = time.perf_counter()
        try:
            response = await self._client.post(
                "/api/chat", json=payload, timeout=timeout_seconds
            )
        except httpx.TimeoutException as exc:
            raise OllamaTimeout(
                f"Inference request exceeded the {timeout_seconds:g}s timeout."
            ) from exc
        except (httpx.HTTPError, OSError) as exc:
            raise OllamaUnavailable(
                "Ollama became unreachable during inference."
            ) from exc
        latency_ms = round((time.perf_counter() - started) * 1000, 1)

        if response.status_code != 200:
            detail = _safe_error_text(response.text)
            lowered = detail.lower()
            if response.status_code == 404 or "not found" in lowered:
                raise OllamaModelNotFound(
                    "The selected model is not available in Ollama."
                )
            if "support" in lowered and ("image" in lowered or "vision" in lowered):
                raise OllamaExecutionError(
                    "The selected model rejected the image input and does not "
                    "support vision requests."
                )
            raise OllamaExecutionError(f"Ollama inference failed: {detail}")

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaExecutionError(
                "Ollama returned an invalid inference response."
            ) from exc
        message = data.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if content is None:
            raise OllamaExecutionError(
                "Ollama returned no message content for this challenge."
            )

        metadata: dict[str, Any] = {
            "ollama_model": data.get("model"),
            "total_duration_ms": _milliseconds(data.get("total_duration")),
            "model_load_duration_ms": _milliseconds(data.get("load_duration")),
            "prompt_eval_duration_ms": _milliseconds(
                data.get("prompt_eval_duration")
            ),
            "generation_duration_ms": _milliseconds(data.get("eval_duration")),
            "prompt_tokens": data.get("prompt_eval_count"),
            "generated_tokens": data.get("eval_count"),
            "done_reason": data.get("done_reason"),
            "client_latency_ms": latency_ms,
        }
        metadata = {
            key: value for key, value in metadata.items() if value is not None
        }
        return ChatResult(content=str(content), latency_ms=latency_ms, metadata=metadata)
