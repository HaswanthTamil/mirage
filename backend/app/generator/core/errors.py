"""Engine exceptions mapped to the API error contract."""

from __future__ import annotations

from typing import Any


class ChallengeError(Exception):
    """Base class for controlled, user-facing engine failures."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    default_message: str = "Unexpected internal error."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class UnsupportedDomainError(ChallengeError):
    status_code = 404
    code = "UNSUPPORTED_DOMAIN"
    default_message = "The requested domain is not supported."


class DomainValidationError(ChallengeError):
    status_code = 422
    code = "INVALID_DOMAIN_DATA"
    default_message = "The visual data is invalid for the selected domain."


class RenderError(ChallengeError):
    status_code = 422
    code = "UNRENDERABLE_CHALLENGE"
    default_message = "The challenge could not be rendered safely."


class OutputValidationError(ChallengeError):
    status_code = 422
    code = "INVALID_RENDERED_IMAGE"
    default_message = "The rendered image does not meet the canonical specification."


class PayloadTooLargeError(ChallengeError):
    status_code = 413
    code = "PAYLOAD_TOO_LARGE"
    default_message = "The request payload is too large."


class RenderTimeoutError(ChallengeError):
    status_code = 500
    code = "RENDER_TIMEOUT"
    default_message = "Rendering the challenge timed out."
