import asyncio
from dataclasses import replace

import httpx
import pytest

from app import config
from app.ollama import (
    OllamaClient,
    OllamaExecutionError,
    OllamaModelNotFound,
    OllamaTimeout,
    OllamaUnavailable,
    build_prompt,
    is_vision_capable,
)


def run(coro):
    return asyncio.run(coro)


def test_list_models():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "llava:latest",
                        "model": "llava:latest",
                        "digest": "sha256:abc",
                        "size": 123,
                        "details": {"family": "llama"},
                    }
                ]
            },
        )

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    models = run(client.list_models())
    run(client.close())
    assert len(models) == 1
    assert models[0].name == "llava:latest"
    assert models[0].digest == "sha256:abc"


def test_vision_capability_patterns_and_allowlist(monkeypatch):
    assert is_vision_capable("llava:latest") is True
    assert is_vision_capable("qwen2.5vl:7b") is True
    assert is_vision_capable("llama3:8b") is False

    monkeypatch.setattr(
        config,
        "settings",
        replace(config.settings, vision_allowlist=("custom-vlm",)),
    )
    assert is_vision_capable("custom-vlm:latest") is True


def test_chat_payload_and_timing_metadata():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        import json

        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "llava",
                "message": {"role": "assistant", "content": "Electronics"},
                "total_duration": 1_890_000_000,
                "load_duration": 10_000_000,
                "prompt_eval_duration": 100_000_000,
                "eval_duration": 500_000_000,
                "prompt_eval_count": 48,
                "eval_count": 9,
                "done_reason": "stop",
            },
        )

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    result = run(
        client.chat(
            model="llava",
            image_base64="aW1hZ2U=",
            question="Which category?",
            temperature=0,
            timeout_seconds=120,
        )
    )
    run(client.close())

    payload = captured["payload"]
    assert payload["model"] == "llava"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"] == {
        "temperature": 0,
        "num_predict": 128,
    }
    assert payload["messages"][0]["images"] == ["aW1hZ2U="]
    assert "Which category?" in payload["messages"][0]["content"]
    assert result.content == "Electronics"
    assert result.metadata["total_duration_ms"] == 1890.0
    assert result.metadata["prompt_tokens"] == 48
    assert result.metadata["generated_tokens"] == 9
    assert result.metadata["done_reason"] == "stop"


def test_timeout_raises_safe_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out", request=request)

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    with pytest.raises(OllamaTimeout):
        run(
            client.chat(
                model="llava",
                image_base64="aW1hZ2U=",
                question="Which category?",
                temperature=0,
                timeout_seconds=1,
            )
        )
    run(client.close())


def test_unavailable_raises_safe_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    with pytest.raises(OllamaUnavailable):
        run(client.list_models())
    run(client.close())


def test_missing_model_handling():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model 'x' not found"})

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    with pytest.raises(OllamaModelNotFound):
        run(
            client.chat(
                model="missing",
                image_base64="aW1hZ2U=",
                question="q",
                temperature=0,
                timeout_seconds=5,
            )
        )
    run(client.close())


def test_vision_rejection_is_reported():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "model does not support vision"})

    client = OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))
    with pytest.raises(OllamaExecutionError, match="vision"):
        run(
            client.chat(
                model="llama3",
                image_base64="aW1hZ2U=",
                question="q",
                temperature=0,
                timeout_seconds=5,
            )
        )
    run(client.close())


def test_prompt_template_contains_question_only():
    prompt = build_prompt("How many red circles?")
    assert "How many red circles?" in prompt
    assert "Return only the answer" in prompt
    assert "red circles" in prompt
