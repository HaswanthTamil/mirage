"""Schema package for common and domain-specific challenge inputs."""

from __future__ import annotations

from .charts import ChartVisualData
from .common import (
    Answer,
    AnswerType,
    ChallengeImage,
    ChallengeRequest,
    ChallengeResponse,
    CompatibleChallengeResponse,
    Difficulty,
    ErrorBody,
    ErrorResponse,
    answer_matches_type,
    validate_color,
)
from .objects import ObjectVisualData, SceneObject
from .ocr import OcrVisualData, TextRegion
from .patterns import PatternVisualData
from .spatial import SpatialVisualData

__all__ = [
    "Answer",
    "AnswerType",
    "ChallengeImage",
    "ChallengeRequest",
    "ChallengeResponse",
    "CompatibleChallengeResponse",
    "ChartVisualData",
    "Difficulty",
    "ErrorBody",
    "ErrorResponse",
    "ObjectVisualData",
    "OcrVisualData",
    "PatternVisualData",
    "SceneObject",
    "SpatialVisualData",
    "TextRegion",
    "answer_matches_type",
    "validate_color",
]
