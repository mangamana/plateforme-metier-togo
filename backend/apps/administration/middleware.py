"""
Mode maintenance : quand il est activé dans les paramètres, les écritures de l'API (POST, PUT, PATCH, DELETE) sont
suspendues pour les non-administrateurs (503, code `maintenance`). Les lectures, la connexion et l'administration
restent disponibles pour ne pas enfermer les administrateurs dehors.
"""

import time

from django.http import JsonResponse

from .models import PlatformSetting

SAFE = {"GET", "HEAD", "OPTIONS"}
ALLOWED_PREFIXES = ("/api/v1/auth/", "/api/v1/admin/")
_CACHE = {"at": 0.0, "value": (False, "")}


def maintenance_state() -> tuple[bool, str]:
    now = time.monotonic()
    if now - _CACHE["at"] > 5:
        try:
            setting = PlatformSetting.objects.filter(pk=1).first()
            _CACHE["value"] = (
                bool(setting and setting.maintenance_mode),
                setting.maintenance_message if setting else "",
            )
        except Exception:  # base indisponible : on ne bloque jamais sur une lecture de configuration
            _CACHE["value"] = (False, "")
        _CACHE["at"] = now
    return _CACHE["value"]


def invalidate_cache() -> None:
    _CACHE["at"] = 0.0


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.method not in SAFE
            and request.path.startswith("/api/")
            and not request.path.startswith(ALLOWED_PREFIXES)
        ):
            active, message = maintenance_state()
            if active:
                return JsonResponse(
                    {
                        "code": "maintenance",
                        "message": message or "La plateforme est en maintenance. Réessayez dans quelques instants.",
                        "fields": {},
                    },
                    status=503,
                )
        return self.get_response(request)
