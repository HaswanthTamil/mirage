"""VisBench Engine 1: deterministic visual challenge generation.

The package also re-exports the draft renderer used by Engine 2's seed workflow.
Keeping those helpers here lets evaluation code continue to use
``from app import generator`` without colliding with Engine 1's submodules.
"""

from .drafts import (
    GeneratorError,
    draft_fingerprint,
    materialize_challenges,
    normalize_draft,
    render_draft,
)

__version__ = "1.0.0"

__all__ = [
    "GeneratorError",
    "draft_fingerprint",
    "materialize_challenges",
    "normalize_draft",
    "render_draft",
    "__version__",
]
