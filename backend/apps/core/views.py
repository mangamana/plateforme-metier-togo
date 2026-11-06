from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .responses import error_payload
from .services import check_database

API_VERSION = "v1"


class HealthView(APIView):
    """État de l'application (ne dépend pas de la base de données)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="État de santé de l'API",
        responses=inline_serializer(
            "HealthResponse",
            {
                "status": serializers.CharField(),
                "service": serializers.CharField(),
                "api_version": serializers.CharField(),
                "environment": serializers.CharField(),
                "timestamp": serializers.DateTimeField(),
            },
        ),
    )
    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "backend",
                "api_version": API_VERSION,
                "environment": settings.ENVIRONMENT,
                "timestamp": timezone.now(),
            }
        )


class DatabaseHealthView(APIView):
    """Vérifie réellement la connexion à PostgreSQL. 503 si la base est inaccessible."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="État de la base de données",
        responses={
            200: inline_serializer(
                "DatabaseHealthResponse",
                {
                    "status": serializers.CharField(),
                    "database": serializers.CharField(),
                    "engine": serializers.CharField(),
                    "latency_ms": serializers.FloatField(),
                    "extensions": serializers.DictField(child=serializers.BooleanField()),
                },
            ),
            503: inline_serializer(
                "DatabaseHealthError",
                {"status": serializers.CharField(), "database": serializers.CharField()},
            ),
        },
    )
    def get(self, request):
        result = check_database()
        http_status = status.HTTP_200_OK if result["status"] == "ok" else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(result, status=http_status)


def handler404(request, exception=None):
    """404 hors DRF : JSON pour l'API, page Django standard sinon."""
    if request.path.startswith("/api/"):
        return JsonResponse(error_payload("not_found", "Ressource introuvable."), status=404)
    from django.views.defaults import page_not_found

    return page_not_found(request, exception)


def handler500(request):
    if request.path.startswith("/api/"):
        return JsonResponse(error_payload("server_error", "Une erreur interne est survenue."), status=500)
    from django.views.defaults import server_error

    return server_error(request)


class LanguageListView(APIView):
    """Langues proposées ; `translated` indique si des traductions existent (jamais de traduction inventée)."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: inline_serializer("PlatformLanguage", {"code": serializers.CharField()}, many=True)})
    def get(self, request):
        from .languages import LANGUAGES

        return Response(
            [{"code": code, "name": name, "reference": code == "fr", "fallback": "fr"} for code, name in LANGUAGES]
        )
