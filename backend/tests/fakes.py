"""Shared fake Ollama client for API and orchestrator tests."""

from __future__ import annotations

from app.ollama import ChatResult, OllamaError, OllamaModel, OllamaUnavailable


class FakeOllama:
    def __init__(
        self,
        *,
        models: list[OllamaModel] | None = None,
        answer_fn=None,
        failures: int = 0,
        list_error: OllamaError | None = None,
    ) -> None:
        self.models = models or [
            OllamaModel(
                name="qwen3-vl:2b",
                model="qwen3-vl:2b",
                digest="sha256:qwen3vl",
            )
        ]
        self.answer_fn = answer_fn or (lambda model, question: "Electronics")
        self.failures = failures
        self.list_error = list_error
        self.calls: list[dict] = []

    async def list_models(self, timeout: float = 10.0) -> list[OllamaModel]:
        if self.list_error is not None:
            raise self.list_error
        return self.models

    async def version(self, timeout: float = 3.0) -> str | None:
        return "0.5.0-test"

    async def chat(self, **kwargs) -> ChatResult:
        self.calls.append(kwargs)
        if self.failures > 0:
            self.failures -= 1
            raise OllamaUnavailable(
                "Ollama became unreachable during inference."
            )
        content = self.answer_fn(kwargs["model"], kwargs["question"])
        return ChatResult(
            content=content,
            latency_ms=123.0,
            metadata={
                "ollama_model": kwargs["model"],
                "total_duration_ms": 100.0,
                "prompt_tokens": 42,
                "generated_tokens": 3,
                "client_latency_ms": 123.0,
            },
        )

    async def close(self) -> None:
        return None
