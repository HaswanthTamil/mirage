"""Generator-scoped routing that keeps the PRD's 400 validation contract."""

from __future__ import annotations

from typing import Any

from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.requests import Request
from starlette.responses import JSONResponse


def validation_details(error: RequestValidationError) -> list[dict[str, Any]]:
    details: list[dict[str, Any]] = []
    for item in error.errors():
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


class GeneratorAPIRoute(APIRoute):
    """Map request-validation failures to Engine 1's 400 response shape.

    Engine 2 keeps FastAPI's default 422 responses because this override only
    applies to routes registered on the generator router.
    """

    def get_route_handler(self):
        original = super().get_route_handler()

        async def custom_route_handler(request: Request):
            try:
                return await original(request)
            except RequestValidationError as exc:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": {
                            "code": "INVALID_REQUEST",
                            "message": "The request fields are invalid.",
                            "details": validation_details(exc),
                        }
                    },
                )

        return custom_route_handler
