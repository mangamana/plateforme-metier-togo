"""Construction des réponses d'erreur au format unique de l'API.

Format : {"code": str, "message": str, "fields": dict (optionnel)}
"""

from typing import Any

from rest_framework.response import Response


def error_payload(code: str, message: str, fields: dict[str, Any] | None = None) -> dict:
    payload: dict[str, Any] = {"code": code, "message": message}
    if fields:
        payload["fields"] = fields
    return payload


def error_response(
    code: str,
    message: str,
    status: int,
    fields: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Response:
    return Response(error_payload(code, message, fields), status=status, headers=headers)
