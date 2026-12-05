import dataclasses
from pathlib import Path

import pytest

import app.config as config
from app.config import Settings, _env_float, _env_int, _env_tuple

ENV_KEYS = (
    "VISBENCH_OLLAMA_URL",
    "VISBENCH_DB_PATH",
    "VISBENCH_CORS_ORIGINS",
    "VISBENCH_MAX_IMAGE_MB",
    "VISBENCH_VISION_MODELS",
    "VISBENCH_VISION_PATTERNS",
)


def clear_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_backend_dir_points_at_the_backend_package_parent():
    assert config.BACKEND_DIR.name == "backend"
    assert (config.BACKEND_DIR / "app").is_dir()


def test_env_int_parses_and_falls_back(monkeypatch):
    monkeypatch.setenv("VISBENCH_TEST_INT", "7")
    assert _env_int("VISBENCH_TEST_INT", 3) == 7
    monkeypatch.setenv("VISBENCH_TEST_INT", "not-an-int")
    assert _env_int("VISBENCH_TEST_INT", 3) == 3
    monkeypatch.delenv("VISBENCH_TEST_INT")
    assert _env_int("VISBENCH_TEST_INT", 3) == 3


def test_env_float_parses_and_falls_back(monkeypatch):
    monkeypatch.setenv("VISBENCH_TEST_FLOAT", "1.5")
    assert _env_float("VISBENCH_TEST_FLOAT", 0.0) == 1.5
    monkeypatch.setenv("VISBENCH_TEST_FLOAT", "bad")
    assert _env_float("VISBENCH_TEST_FLOAT", 0.0) == 0.0


def test_env_tuple_trims_and_skips_empty_entries(monkeypatch):
    monkeypatch.setenv("VISBENCH_TEST_TUPLE", " a , ,b,  c ")
    assert _env_tuple("VISBENCH_TEST_TUPLE") == ("a", "b", "c")
    monkeypatch.delenv("VISBENCH_TEST_TUPLE")
    assert _env_tuple("VISBENCH_TEST_TUPLE") == ()


def test_from_env_uses_documented_defaults(monkeypatch):
    clear_env(monkeypatch)
    settings = Settings.from_env()
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.db_path == config.BACKEND_DIR / "data" / "evaluations.db"
    assert settings.cors_origins == (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )
    assert settings.max_image_bytes == 12 * 1024 * 1024
    assert settings.vision_patterns == config.DEFAULT_VISION_PATTERNS
    assert settings.vision_allowlist == ()


def test_from_env_reads_and_normalizes_overrides(monkeypatch):
    monkeypatch.setenv("VISBENCH_OLLAMA_URL", "http://ollama.local:9999/")
    monkeypatch.setenv("VISBENCH_DB_PATH", "/tmp/visbench-custom.db")
    monkeypatch.setenv("VISBENCH_CORS_ORIGINS", "http://one.test, http://two.test")
    monkeypatch.setenv("VISBENCH_MAX_IMAGE_MB", "2")
    monkeypatch.setenv("VISBENCH_VISION_MODELS", " custom-vlm , llava ")
    monkeypatch.setenv("VISBENCH_VISION_PATTERNS", r"custom, qwen-vl")

    settings = Settings.from_env()
    assert settings.ollama_base_url == "http://ollama.local:9999"
    assert settings.db_path == Path("/tmp/visbench-custom.db")
    assert settings.cors_origins == ("http://one.test", "http://two.test")
    assert settings.max_image_bytes == 2 * 1024 * 1024
    assert settings.vision_allowlist == ("custom-vlm", "llava")
    assert settings.vision_patterns == ("custom", "qwen-vl")


def test_from_env_invalid_image_size_falls_back(monkeypatch):
    monkeypatch.setenv("VISBENCH_MAX_IMAGE_MB", "huge")
    assert Settings.from_env().max_image_bytes == 12 * 1024 * 1024


def test_from_env_empty_cors_falls_back(monkeypatch):
    monkeypatch.setenv("VISBENCH_CORS_ORIGINS", " , ")
    assert Settings.from_env().cors_origins == (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )


def test_settings_are_immutable():
    settings = Settings.from_env()
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.ollama_base_url = "http://changed"  # type: ignore[misc]
