"""Restricted demo model catalog.

The hackathon demo only exposes three named vision models. Ollama tags differ
slightly from the names people use in conversation, so each catalog entry keeps
a canonical pull tag plus a small set of accepted aliases.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .ollama import OllamaModel


@dataclass(frozen=True)
class CatalogModel:
    id: str
    display_name: str
    parameter_size: str
    family: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
    recommended_timeout_seconds: int = 120

    def matches(self, requested: str) -> bool:
        value = requested.strip().lower()
        if not value:
            return False
        candidates = {self.id.lower(), self.display_name.lower()}
        candidates.update(alias.lower() for alias in self.aliases)
        if value in candidates:
            return True
        # Accept a bare family name (for example "qwen3-vl") when it is unique
        # to this catalog entry.
        return value == self.id.split(":", 1)[0].lower()


CATALOG: tuple[CatalogModel, ...] = (
    CatalogModel(
        id="qwen3-vl:2b",
        display_name="Qwen3-VL 2B",
        parameter_size="2B",
        family="qwen3-vl",
        aliases=(
            "qwen3-vl",
            "qwen3-vl:2b",
            "qwen3-vl-2b",
            "qwen3vl:2b",
            "qwen3-vl 2b",
        ),
    ),
    CatalogModel(
        id="moondream:1.8b",
        display_name="Moondream 1.8B",
        parameter_size="1.8B",
        family="moondream",
        aliases=(
            "moondream",
            "moondream:1.8b",
            "moondream:latest",
            "moondream-1.8b",
            "moondream 1.8b",
        ),
    ),
    CatalogModel(
        id="granite3.2-vision:2b",
        display_name="Granite 3.2 Vision 2B",
        parameter_size="2B",
        family="granite3.2-vision",
        aliases=(
            "granite3.2-vision",
            "granite3.2-vision:2b",
            "granite3.2-vision:latest",
            "granite-3.2-vision:2b",
            "granite3.2vision:2b",
            "granite 3.2 vision 2b",
        ),
        # CPU inference takes roughly 220-245s per image on the demo machine.
        # 360s leaves headroom while staying under the 600s API limit.
        recommended_timeout_seconds=360,
    ),
)


def resolve(requested: str) -> CatalogModel | None:
    """Map a user-facing name to a catalog entry."""
    for entry in CATALOG:
        if entry.matches(requested):
            return entry
    return None


def _base(name: str) -> str:
    return name.strip().lower().split(":", 1)[0]


def match_installed(
    entry: CatalogModel, installed: list[OllamaModel]
) -> OllamaModel | None:
    """Find the installed Ollama tag that satisfies a catalog entry."""
    target_base = _base(entry.id)
    canonical = entry.id.lower()
    aliases = {alias.lower() for alias in entry.aliases}
    for model in installed:
        if model.name.lower() == canonical:
            return model
    for model in installed:
        if model.name.lower() in aliases:
            return model
    for model in installed:
        if _base(model.name) == target_base:
            return model
    return None
