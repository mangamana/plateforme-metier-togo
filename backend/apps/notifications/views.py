"""API des notifications : toujours limitées à l'utilisateur connecté (celles des autres renvoient 404)."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import channels, services
from .models import Notification
from .serializers import NotificationSerializer, PreferenceUpdateSerializer


class NotificationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    @extend_schema(parameters=[OpenApiParameter("unread", bool, description="Seulement les non lues")])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        queryset = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread") in ("1", "true", "True"):
            queryset = queryset.filter(read_at__isnull=True)
        return queryset


class UnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=inline_serializer("UnreadCount", {"count": serializers.IntegerField()}))
    def get(self, request):
        return Response({"count": Notification.objects.filter(user=request.user, read_at__isnull=True).count()})


class MarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: NotificationSerializer})
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(NotificationSerializer(notification).data)


class MarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=inline_serializer("MarkedRead", {"updated": serializers.IntegerField()}))
    def post(self, request):
        updated = Notification.objects.filter(user=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return Response({"updated": updated})


PREFERENCES_RESPONSE = inline_serializer(
    "NotificationPreferences",
    {"channels_available": serializers.DictField(), "preferences": serializers.ListField()},
)


class PreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    def _payload(self, user):
        return {"channels_available": channels.available_channels(), "preferences": services.preferences_for(user)}

    @extend_schema(
        summary="Préférences de notification et canaux réellement disponibles",
        responses=PREFERENCES_RESPONSE,
    )
    def get(self, request):
        return Response(self._payload(request.user))

    @extend_schema(
        request=PreferenceUpdateSerializer,
        responses=PREFERENCES_RESPONSE,
        summary="Modifier la préférence d'un type d'événement",
    )
    def put(self, request):
        serializer = PreferenceUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        type_ = data.pop("type")
        available = channels.available_channels()
        for channel in ("sms", "email"):
            if data.get(channel) and not available[channel]:
                raise ValidationError({channel: ["Ce canal n'est pas disponible pour le moment."]})
        services.update_preference(request.user, type_, **data)
        return Response(self._payload(request.user))
