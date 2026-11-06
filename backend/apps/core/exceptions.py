"""
Gestionnaire d'exceptions DRF centralisé.

Toutes les erreurs de l'API sont renvoyées au format :
    {"code": "...", "message": "...", "fields": {...}}
Les erreurs inattendues sont journalisées côté serveur et ne divulguent
aucun détail technique au client.

Une exception levée avec un code et un message précis, par exemple
`PermissionDenied("…", code="phone_not_verified")`, conserve ce code et ce message.
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework_simplejwt.exceptions import InvalidToken

from .responses import error_response
from .signals import access_denied

logger = logging.getLogger(__name__)

# Codes stables exposés au frontend (voir docs/api.md § 1).
ERROR_CODES: dict[type[exceptions.APIException], tuple[str, str]] = {
    exceptions.ValidationError: ("validation_error", "Certains champs sont invalides."),
    exceptions.ParseError: ("parse_error", "La requête est mal formée."),
    exceptions.NotAuthenticated: ("not_authenticated", "Authentification requise."),
    # Avant AuthenticationFailed (dont InvalidToken hérite) : le frontend tente alors un rafraîchissement.
    InvalidToken: ("token_not_valid", "Session expirée ou jeton invalide."),
    exceptions.AuthenticationFailed: ("authentication_failed", "Authentification invalide."),
    exceptions.PermissionDenied: ("permission_denied", "Vous n'avez pas l'autorisation d'effectuer cette action."),
    exceptions.NotFound: ("not_found", "Ressource introuvable."),
    exceptions.MethodNotAllowed: ("method_not_allowed", "Méthode non autorisée."),
    exceptions.NotAcceptable: ("not_acceptable", "Format de réponse non disponible."),
    exceptions.UnsupportedMediaType: ("unsupported_media_type", "Type de contenu non pris en charge."),
    exceptions.Throttled: ("rate_limited", "Trop de requêtes. Veuillez réessayer plus tard."),
}


def _code_and_message(exc: exceptions.APIException) -> tuple[str, str]:
    detail = exc.detail if isinstance(exc.detail, str) else None
    code = exc.detail.code if detail is not None and hasattr(exc.detail, "code") else None

    for exc_class, (default_code, default_message) in ERROR_CODES.items():
        if isinstance(exc, exc_class):
            # Code et message personnalisés conservés s'ils diffèrent des valeurs par défaut de DRF.
            custom_code = code if code and code != exc.default_code else None
            custom_message = detail if detail and detail != str(exc.default_detail) else None
            if isinstance(exc, InvalidToken | exceptions.ValidationError):
                custom_message = None
            return custom_code or default_code, custom_message or default_message

    # Exceptions propres au projet (sous-classes d'APIException avec default_code).
    return code or exc.default_code or "error", detail or "Erreur."


def api_exception_handler(exc, context):
    # Exceptions Django converties en équivalents DRF (comme le fait DRF par défaut).
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)

    if response is None:
        # Erreur non prévue : journalisée avec la trace, réponse générique.
        logger.exception("Erreur inattendue dans l'API", exc_info=exc)
        return error_response(
            "server_error",
            "Une erreur interne est survenue.",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.PermissionDenied):
        request = context.get("request")
        if request is not None and getattr(request, "user", None) and request.user.is_authenticated:
            view = context.get("view")
            access_denied.send(sender=None, request=request, view_name=type(view).__name__ if view else "")

    code, message = _code_and_message(exc)
    fields = None
    if isinstance(exc, exceptions.ValidationError):
        detail = exc.detail
        fields = detail if isinstance(detail, dict) else {"non_field_errors": detail}
    elif isinstance(exc, exceptions.Throttled) and exc.wait:
        message = f"Trop de requêtes. Réessayez dans {int(exc.wait)} secondes."

    headers = {key: value for key, value in response.items() if key in ("Retry-After", "WWW-Authenticate", "Allow")}
    return error_response(code, message, response.status_code, fields=fields, headers=headers)
