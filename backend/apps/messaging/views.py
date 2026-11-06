"""
API de la messagerie : /api/v1/conversations/…, /api/v1/messages/…, /api/v1/blocks/…

Un utilisateur n'accède QU'à ses conversations : les autres renvoient 404, y compris
pour les administrateurs (l'examen d'une conversation signalée passe par l'administration,
journalisé).
"""

import mimetypes

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import selectors, services
from .models import ConversationParticipant, Message, MessageAttachment, UserBlock
from .serializers import (
    BlockCreateSerializer,
    BlockSerializer,
    ConversationSerializer,
    MessageSerializer,
    ReportCreateSerializer,
    StartConversationSerializer,
    can_send,
)

PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


def conversation_payload(request, conversation):
    annotated = selectors.conversations_for(request.user).get(pk=conversation.pk)
    data = ConversationSerializer(annotated, context={"request": request}).data
    data["can_send"] = can_send(annotated, request.user)
    return data


class ConversationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ConversationSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "conversation_create"

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return selectors.Conversation.objects.none()
        return selectors.conversations_for(self.request.user)

    @extend_schema(
        request=StartConversationSerializer,
        summary="Ouvrir (ou retrouver) la conversation liée à une demande ou à une proposition",
        responses={201: ConversationSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = StartConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("job_application"):
            conversation, created = services.start_application_conversation(
                request.user, serializer.validated_data["job_application"]
            )
        else:
            conversation, created = services.start_conversation(
                request.user, serializer.validated_data["request"], serializer.validated_data.get("proposal")
            )
        return Response(
            conversation_payload(request, conversation),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ConversationSerializer})
    def get(self, request, pk):
        conversation = services.get_conversation(request.user, pk)
        return Response(conversation_payload(request, conversation))


class MessageListCreateView(APIView):
    """
    GET  : messages en ordre chronologique. `after=<date ISO>` ne renvoie que les nouveaux (interrogation
           régulière par le frontend) ; `before=<date ISO>` charge l'historique plus ancien ; `limit` ≤ 100.
    POST : envoyer un message (JSON, ou multipart avec fichiers `files`).
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    throttle_scope = "message_send"

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    @extend_schema(
        parameters=[
            OpenApiParameter("after", str, description="Date ISO 8601 : messages plus récents"),
            OpenApiParameter("before", str, description="Date ISO 8601 : messages plus anciens"),
            OpenApiParameter("limit", int),
        ],
        responses=inline_serializer(
            "MessagePage", {"results": MessageSerializer(many=True), "has_more": serializers.BooleanField()}
        ),
    )
    def get(self, request, pk):
        conversation = services.get_conversation(request.user, pk)
        queryset = conversation.messages.filter(is_hidden=False).prefetch_related("attachments")
        raw_limit = request.query_params.get("limit", "")
        limit = min(max(int(raw_limit), 1), MAX_PAGE_SIZE) if raw_limit.isdigit() else PAGE_SIZE

        def cursor(name):
            raw = request.query_params.get(name)
            if not raw:
                return None
            parsed = parse_datetime(raw.replace(" ", "+"))
            if parsed is None:
                raise ValidationError({name: ["Date invalide (format ISO 8601)."]})
            return parsed

        after, before = cursor("after"), cursor("before")
        if after:
            items = list(queryset.filter(created_at__gt=after).order_by("created_at")[: limit + 1])
            has_more = len(items) > limit
            items = items[:limit]
        else:
            if before:
                queryset = queryset.filter(created_at__lt=before)
            newest = list(queryset.order_by("-created_at")[: limit + 1])
            has_more = len(newest) > limit
            items = list(reversed(newest[:limit]))
        other_read = (
            ConversationParticipant.objects.filter(conversation=conversation)
            .exclude(user=request.user)
            .values_list("last_read_at", flat=True)
            .first()
        )
        data = MessageSerializer(items, many=True, context={"request": request, "other_last_read_at": other_read}).data
        return Response({"results": data, "has_more": has_more})

    @extend_schema(
        request=inline_serializer(
            "SendMessage",
            {
                "body": serializers.CharField(required=False),
                "files": serializers.ListField(child=serializers.FileField(), required=False),
            },
        ),
        responses={201: MessageSerializer},
    )
    def post(self, request, pk):
        conversation = services.get_conversation(request.user, pk)
        with transaction.atomic():
            message = services.send_message(
                conversation, request.user, request.data.get("body", ""), request.FILES.getlist("files")
            )
        message = Message.objects.prefetch_related("attachments").get(pk=message.pk)
        return Response(MessageSerializer(message, context={"request": request}).data, status=status.HTTP_201_CREATED)


class AudioMessageView(APIView):
    """Message vocal : enregistrement audio validé, stocké en privé, lisible des seuls participants."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "message_send"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer("AudioMessageUpload", {"audio": serializers.FileField()}),
        responses={201: MessageSerializer},
    )
    def post(self, request, pk):
        conversation = services.get_conversation(request.user, pk)
        message = services.send_audio_message(conversation, request.user, request.FILES.get("audio"))
        message = Message.objects.prefetch_related("attachments").get(pk=message.pk)
        return Response(MessageSerializer(message, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        services.mark_read(services.get_conversation(request.user, pk), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=inline_serializer("MessagesUnread", {"count": serializers.IntegerField()}))
    def get(self, request):
        return Response({"count": selectors.unread_messages(request.user).count()})


class AttachmentDownloadView(APIView):
    """Pièce jointe d'un message : uniquement pour les deux participants."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, attachment_id):
        attachment = get_object_or_404(
            MessageAttachment.objects.select_related("message"),
            pk=attachment_id,
            message__conversation__participants__user=request.user,
            message__is_hidden=False,
        )
        response = FileResponse(
            attachment.file.open("rb"),
            filename=attachment.original_name,
            content_type=attachment.content_type or mimetypes.guess_type(attachment.file.name)[0],
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response


class ConversationReportView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "abuse_report"

    @extend_schema(request=ReportCreateSerializer, responses={201: None}, summary="Signaler l'autre participant")
    def post(self, request, pk):
        conversation = services.get_conversation(request.user, pk)
        serializer = ReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.report_user(request.user, conversation, **serializer.validated_data)
        return Response(
            {"detail": "Merci, votre signalement sera examiné par l'administration."}, status=status.HTTP_201_CREATED
        )


class BlockListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BlockSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserBlock.objects.none()
        return UserBlock.objects.filter(blocker=self.request.user).select_related("blocked")

    @extend_schema(request=BlockCreateSerializer, responses={201: BlockSerializer})
    def post(self, request, *args, **kwargs):
        serializer = BlockCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        block = services.block_user(request.user, serializer.validated_data["user"])
        return Response(BlockSerializer(block).data, status=status.HTTP_201_CREATED)


class BlockDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, user_id):
        services.unblock_user(request.user, user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
