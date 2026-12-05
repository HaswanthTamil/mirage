"""Challenge packaging pipeline: validate -> render -> normalize -> pack."""

from __future__ import annotations

import base64
from typing import Any

from pydantic import BaseModel, ValidationError

from ..core.errors import ChallengeError, DomainValidationError, RenderError
from ..core.normalizer import encode_png, normalize_image
from ..core.registry import get_domain
from ..core.validator import (
    validate_challenge_response,
    validate_renderer_output,
    verify_png_bytes,
)
from ..schemas.common import (
    ChallengeImage,
    ChallengeRequest,
    ChallengeResponse,
    CompatibleChallengeResponse,
)


def _serialize_validation_errors(error: ValidationError) -> list[dict[str, Any]]:
    details: list[dict[str, Any]] = []
    for item in error.errors(include_url=False):
        context = item.get("ctx") or {}
        safe_context = {
            key: value if isinstance(value, (str, int, float, bool)) else str(value)
            for key, value in context.items()
        }
        details.append(
            {
                "loc": [str(part) for part in item.get("loc", ())],
                "msg": item.get("msg", "Invalid value"),
                "type": item.get("type", "value_error"),
                **({"ctx": safe_context} if safe_context else {}),
            }
        )
    return details


def validate_visual_data(
    domain: str,
    visual_data: dict[str, Any],
) -> BaseModel:
    registration = get_domain(domain)
    try:
        return registration.schema.model_validate(visual_data)
    except ValidationError as exc:
        raise DomainValidationError(details=_serialize_validation_errors(exc)) from exc


def build_challenge(
    request: ChallengeRequest,
    *,
    include_visual_data: bool = False,
) -> ChallengeResponse | CompatibleChallengeResponse:
    """Build exactly one standardized challenge from one validated request."""

    registration = get_domain(request.domain)
    validated_visual_data = validate_visual_data(request.domain, request.visual_data)

    try:
        rendered = registration.renderer.render(validated_visual_data)
    except ChallengeError:
        raise
    except MemoryError as exc:
        raise RenderError("The renderer ran out of memory.") from exc
    except Exception as exc:  # noqa: BLE001 - convert to a controlled API error
        raise RenderError(
            f"The renderer failed with {type(exc).__name__}: {exc}"
        ) from exc

    validate_renderer_output(rendered)
    normalized = normalize_image(rendered)
    png = encode_png(normalized)
    verify_png_bytes(png)
    encoded = base64.b64encode(png).decode("ascii")

    image = ChallengeImage(data=encoded)
    payload = {
        "image": image,
        "question": request.question,
        "answer": request.answer,
        "answer_type": request.answer_type,
        "difficulty": request.difficulty,
        "domain": request.domain,
    }

    if include_visual_data:
        response: ChallengeResponse | CompatibleChallengeResponse = (
            CompatibleChallengeResponse(
                **payload,
                visual_data=request.visual_data,
            )
        )
    else:
        response = ChallengeResponse(**payload)

    validate_challenge_response(response)
    return response
