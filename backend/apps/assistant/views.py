from pathlib import PurePath

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.messaging.services import AUDIO_CONTENT_TYPES, AUDIO_FORMATS, detect_audio

from . import providers, services


class StatusView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        responses={
            200: inline_serializer(
                "AiStatus",
                {
                    "assistant": serializers.BooleanField(),
                    "transcription": serializers.BooleanField(),
                    "provider": serializers.CharField(),
                    "message": serializers.CharField(),
                },
            )
        }
    )
    def get(self, request):
        return Response(providers.status_payload())


class SearchView(APIView):
    """Recherche en langage naturel sur les données réelles (sans fournisseur d'IA)."""

    permission_classes = [AllowAny]
    throttle_scope = "ai_search"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        parameters=[OpenApiParameter("q", str, required=True)],
        responses={200: inline_serializer("NaturalSearch", {"query": serializers.CharField()})},
    )
    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if len(query) < 3:
            raise ValidationError({"q": ["Décrivez votre recherche en quelques mots (3 caractères minimum)."]})
        return Response(services.search(query[:300]))


class RecommendationsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: inline_serializer("Recommendations", {"personalized": serializers.BooleanField()})})
    def get(self, request):
        return Response(services.recommendations(request.user))


class AssistantView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "ai_request"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer(
            "AssistantRequest", {"message": serializers.CharField(), "history": serializers.ListField(required=False)}
        ),
        responses={200: inline_serializer("AssistantReply", {"answer": serializers.CharField()})},
    )
    def post(self, request):
        message = str(request.data.get("message", "")).strip()
        if len(message) < 2:
            raise ValidationError({"message": ["Posez votre question."]})
        history = request.data.get("history") or []
        if not isinstance(history, list):
            raise ValidationError({"history": ["Historique invalide."]})
        # La configuration est vérifiée avant toute recherche : pas de travail inutile, message explicite.
        if not providers.ai_configured():
            raise providers.AiNotConfigured()
        return Response(services.assistant_reply(message, [h for h in history if isinstance(h, dict)]))


class WritingHelpView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "ai_request"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer(
            "WritingHelpRequest",
            {
                "kind": serializers.ChoiceField(choices=list(services.WRITING_KINDS)),
                "text": serializers.CharField(),
                "instruction": serializers.CharField(required=False),
            },
        ),
        responses={200: inline_serializer("WritingHelpReply", {"text": serializers.CharField()})},
    )
    def post(self, request):
        kind = str(request.data.get("kind", ""))
        text = str(request.data.get("text", "")).strip()
        if kind not in services.WRITING_KINDS:
            raise ValidationError({"kind": ["Type de texte inconnu."]})
        if len(text) < 10:
            raise ValidationError({"text": ["Saisissez d'abord un premier texte (10 caractères minimum)."]})
        if not providers.ai_configured():
            raise providers.AiNotConfigured()
        return Response({"text": services.writing_help(kind, text, str(request.data.get("instruction", "")))})


class TranscribeView(APIView):
    """Transcription d'un enregistrement vocal : disponible uniquement si un moteur est configuré."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_scope = "ai_request"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer("TranscribeRequest", {"audio": serializers.FileField()}),
        responses={200: inline_serializer("Transcription", {"text": serializers.CharField()})},
    )
    def post(self, request):
        if not providers.transcription_configured():
            raise providers.TranscriptionNotConfigured()
        upload = request.FILES.get("audio")
        if upload is None:
            raise ValidationError({"audio": ["Aucun enregistrement reçu."]})
        extension = PurePath(upload.name or "").suffix.lower().lstrip(".")
        if extension not in AUDIO_FORMATS:
            raise ValidationError({"audio": ["Format audio non autorisé."]})
        if upload.size == 0 or upload.size > settings.AUDIO_MAX_MB * 1024 * 1024:
            raise ValidationError(
                {"audio": [f"Enregistrement vide ou trop volumineux ({settings.AUDIO_MAX_MB} Mo max)."]}
            )
        content = upload.read()
        real = detect_audio(content[:16])
        if real is None or real != AUDIO_FORMATS[extension]:
            raise ValidationError({"audio": ["Le contenu du fichier ne correspond pas à un enregistrement audio."]})
        text = providers.transcribe(
            content, f"voix.{real}", AUDIO_CONTENT_TYPES[real], str(request.data.get("language", ""))[:5]
        )
        return Response({"text": text})
