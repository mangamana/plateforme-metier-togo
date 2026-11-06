"""
Fournisseurs d'IA et de transcription, interchangeables et configurés par variables d'environnement.

Aucune clé ne passe par le frontend. Sans fournisseur configuré, les fonctions qui en dépendent répondent par une
erreur explicite (503) : jamais de réponse simulée ou inventée.

    AI_PROVIDER = none | anthropic | openai_compatible
    AI_API_KEY, AI_MODEL, AI_BASE_URL (openai_compatible), AI_TIMEOUT_SECONDS
    TRANSCRIPTION_PROVIDER = none | openai_compatible
    TRANSCRIPTION_API_KEY, TRANSCRIPTION_MODEL, TRANSCRIPTION_BASE_URL
"""

import json
import logging
import urllib.error
import urllib.request
import uuid

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)


class AiNotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "ai_not_configured"
    default_detail = (
        "L'assistant n'est pas disponible : aucun fournisseur d'intelligence artificielle "
        "n'est configuré sur ce serveur."
    )


class TranscriptionNotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "transcription_not_configured"
    default_detail = "La transcription vocale n'est pas disponible : aucun moteur n'est configuré sur ce serveur."


class ProviderError(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "ai_provider_error"
    default_detail = "Le fournisseur d'intelligence artificielle n'a pas répondu correctement. Réessayez plus tard."


def ai_provider() -> str:
    return (settings.AI_PROVIDER or "none").strip().lower()


def transcription_provider() -> str:
    return (settings.TRANSCRIPTION_PROVIDER or "none").strip().lower()


def ai_configured() -> bool:
    return ai_provider() in ("anthropic", "openai_compatible") and bool(settings.AI_API_KEY)


def transcription_configured() -> bool:
    return transcription_provider() == "openai_compatible" and bool(settings.TRANSCRIPTION_API_KEY)


def status_payload() -> dict:
    return {
        "assistant": ai_configured(),
        "transcription": transcription_configured(),
        "provider": ai_provider() if ai_configured() else "none",
        "message": "" if ai_configured() else AiNotConfigured.default_detail,
    }


def _post_json(url: str, payload: dict, headers: dict) -> dict:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **headers}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.AI_TIMEOUT_SECONDS) as response:  # noqa: S310
            return json.loads(response.read())
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("Échec d'appel au fournisseur d'IA : %s", type(exc).__name__)
        raise ProviderError() from exc


def complete(system: str, messages: list[dict], max_tokens: int = 700) -> str:
    """Réponse du modèle à une conversation (`messages` : [{role: user|assistant, content: str}])."""
    if not ai_configured():
        raise AiNotConfigured()
    provider = ai_provider()
    if provider == "anthropic":
        data = _post_json(
            (settings.AI_BASE_URL or "https://api.anthropic.com") + "/v1/messages",
            {"model": settings.AI_MODEL, "max_tokens": max_tokens, "system": system, "messages": messages},
            {"x-api-key": settings.AI_API_KEY, "anthropic-version": "2023-06-01"},
        )
        try:
            return "".join(block.get("text", "") for block in data["content"] if block.get("type") == "text").strip()
        except (KeyError, TypeError) as exc:
            raise ProviderError() from exc
    data = _post_json(
        (settings.AI_BASE_URL or "https://api.openai.com/v1") + "/chat/completions",
        {
            "model": settings.AI_MODEL,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, *messages],
        },
        {"Authorization": f"Bearer {settings.AI_API_KEY}"},
    )
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ProviderError() from exc


def transcribe(content: bytes, filename: str, content_type: str, language: str = "") -> str:
    """Transcription d'un enregistrement (API compatible « /audio/transcriptions »)."""
    if not transcription_configured():
        raise TranscriptionNotConfigured()
    boundary = uuid.uuid4().hex
    model = settings.TRANSCRIPTION_MODEL
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{model}\r\n'.encode()]
    if language:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="language"\r\n\r\n{language}\r\n'.encode())
    parts.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        + content
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    request = urllib.request.Request(
        (settings.TRANSCRIPTION_BASE_URL or "https://api.openai.com/v1") + "/audio/transcriptions",
        data=b"".join(parts),
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Authorization": f"Bearer {settings.TRANSCRIPTION_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.AI_TIMEOUT_SECONDS) as response:  # noqa: S310
            return str(json.loads(response.read()).get("text", "")).strip()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("Échec de transcription : %s", type(exc).__name__)
        raise ProviderError() from exc
