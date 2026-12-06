from app import catalog
from app.ollama import OllamaModel


def test_catalog_contains_exactly_the_three_demo_models():
    assert [entry.id for entry in catalog.CATALOG] == [
        "qwen3-vl:2b",
        "moondream:1.8b",
        "granite3.2-vision:2b",
    ]
    assert [entry.display_name for entry in catalog.CATALOG] == [
        "Qwen3-VL 2B",
        "Moondream 1.8B",
        "Granite 3.2 Vision 2B",
    ]
    assert [entry.recommended_timeout_seconds for entry in catalog.CATALOG] == [
        120,
        120,
        360,
    ]


def test_resolve_accepts_display_names_aliases_and_bare_families():
    assert catalog.resolve("Qwen3-VL 2B").id == "qwen3-vl:2b"
    assert catalog.resolve("qwen3-vl").id == "qwen3-vl:2b"
    assert catalog.resolve(" Moondream 1.8B ").id == "moondream:1.8b"
    assert catalog.resolve("moondream:latest").id == "moondream:1.8b"
    assert catalog.resolve("granite 3.2 vision 2b").id == "granite3.2-vision:2b"


def test_resolve_rejects_unlisted_models():
    assert catalog.resolve("llava:latest") is None
    assert catalog.resolve("") is None


def test_match_installed_prefers_an_exact_tag_then_a_family_match():
    entry = catalog.resolve("moondream:1.8b")
    assert entry is not None
    installed = [
        OllamaModel(name="moondream:latest", digest="sha256:latest"),
        OllamaModel(name="moondream:1.8b", digest="sha256:18b"),
    ]
    assert catalog.match_installed(entry, installed).digest == "sha256:18b"

    family_only = [OllamaModel(name="moondream:latest", digest="sha256:latest")]
    assert catalog.match_installed(entry, family_only).name == "moondream:latest"


def test_match_installed_returns_none_for_unrelated_models():
    entry = catalog.resolve("granite3.2-vision:2b")
    assert entry is not None
    assert catalog.match_installed(entry, [OllamaModel(name="llava:latest")]) is None
