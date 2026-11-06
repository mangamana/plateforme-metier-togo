"""
API des demandes de services : /api/v1/service-requests/…

- le client gère SES demandes (les autres lui sont invisibles : 404) ;
- les professionnels consultent les demandes publiées (`/available/`) sans jamais voir les
  coordonnées ni l'adresse précise du client ;
- toute règle métier est dans `services.py`.
"""

import mimetypes

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from apps.accounts.roles import RoleCode

from . import selectors, services
from .exceptions import InvalidTransition
from .models import ServiceRequest, ServiceRequestAttachment
from .serializers import (
    CancelSerializer,
    EventSerializer,
    OwnerServiceRequestSerializer,
    ProfessionalServiceRequestSerializer,
    RequestAttachmentSerializer,
    ServiceRequestWriteSerializer,
)

IsClient = HasRole.for_roles(RoleCode.CLIENT)
IsProfessional = HasRole.for_roles(RoleCode.PROFESSIONAL)

FILTER_PARAMETERS = [
    OpenApiParameter("category", int),
    OpenApiParameter("profession", int),
    OpenApiParameter("specialty", int),
    OpenApiParameter("region", int, description="Région, préfecture, commune… (toute localité et ses descendantes)"),
    OpenApiParameter("budget_min", int, description="Budget maximal de la demande ≥ cette valeur (ou non précisé)"),
    OpenApiParameter("budget_max", int, description="Budget minimal de la demande ≤ cette valeur (ou non précisé)"),
    OpenApiParameter("urgency", str, enum=ServiceRequest.Urgency.values),
    OpenApiParameter("q", str, description="Recherche dans le titre et la description (accents ignorés)"),
    OpenApiParameter("matching", bool, description="Seulement les demandes correspondant à mes métiers"),
    OpenApiParameter("ordering", str, enum=list(selectors.ORDERINGS)),
]


def serializer_for(user, request_obj, context):
    """Sérialiseur propriétaire (client, administrateur) ou professionnel selon le lecteur."""
    if request_obj.client_id == user.pk or user.is_platform_admin:
        return OwnerServiceRequestSerializer
    return ProfessionalServiceRequestSerializer


class RequestMixin:
    """Chargement d'une demande avec contrôle de visibilité (invisible = 404)."""

    def get_request_object(self, pk, *, owner_only: bool = False) -> ServiceRequest:
        obj = get_object_or_404(
            selectors.with_counts(
                ServiceRequest.objects.select_related(
                    "category", "profession", "specialty", "location", "client", "provider__user", "review"
                )
            ),
            pk=pk,
        )
        user = self.request.user
        if not services.can_view_request(user, obj):
            raise NotFound("Demande introuvable.")
        if owner_only and obj.client_id != user.pk:
            raise PermissionDenied("Seul le client peut effectuer cette action.")
        return obj

    def respond(self, obj, status_code=status.HTTP_200_OK):
        obj = ServiceRequestRefresh.fetch(obj.pk)
        serializer = serializer_for(self.request.user, obj, {})
        return Response(serializer(obj, context={"request": self.request}).data, status=status_code)


class ServiceRequestRefresh:
    @staticmethod
    def fetch(pk):
        return selectors.with_counts(
            ServiceRequest.objects.select_related(
                "category", "profession", "specialty", "location", "client", "provider__user", "review"
            )
        ).get(pk=pk)


class RequestListCreateView(generics.ListCreateAPIView):
    """GET : mes demandes (filtre `status`). POST : créer une demande (rôle CLIENT)."""

    permission_classes = [IsAuthenticated, IsClient]
    serializer_class = OwnerServiceRequestSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "request_create"

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(parameters=[OpenApiParameter("status", str, enum=ServiceRequest.Status.values)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ServiceRequest.objects.none()
        return selectors.client_requests(self.request.user, self.request.query_params.get("status"))

    @extend_schema(request=ServiceRequestWriteSerializer, responses={201: OwnerServiceRequestSerializer})
    def post(self, request, *args, **kwargs):
        serializer = ServiceRequestWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = services.create_request(request.user, serializer.validated_data)
        fresh = ServiceRequestRefresh.fetch(created.pk)
        return Response(
            OwnerServiceRequestSerializer(fresh, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class AvailableRequestListView(generics.ListAPIView):
    """Demandes publiées visibles par un professionnel (rôle PROFESSIONAL)."""

    permission_classes = [IsAuthenticated, IsProfessional]
    serializer_class = ProfessionalServiceRequestSerializer
    filter_backends = []  # filtres et tri gérés par le sélecteur (le tri global DRF écraserait `ordering`)

    @extend_schema(parameters=FILTER_PARAMETERS)
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ServiceRequest.objects.none()
        return selectors.available_requests(self.request.user, self.request.query_params)


class RequestDetailView(RequestMixin, APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Détail d'une demande (vue adaptée au lecteur)", responses={200: OwnerServiceRequestSerializer}
    )
    def get(self, request, pk):
        return self.respond(self.get_request_object(pk))

    @extend_schema(request=ServiceRequestWriteSerializer, responses={200: OwnerServiceRequestSerializer})
    def patch(self, request, pk):
        obj = self.get_request_object(pk, owner_only=True)
        serializer = ServiceRequestWriteSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_request(obj, request.user, serializer.validated_data)
        return self.respond(obj)

    @extend_schema(summary="Supprimer un brouillon", responses={204: None})
    def delete(self, request, pk):
        obj = self.get_request_object(pk, owner_only=True)
        if obj.status != ServiceRequest.Status.DRAFT:
            raise InvalidTransition("Seul un brouillon peut être supprimé ; annulez la demande sinon.")
        for attachment in obj.attachments.all():
            services.delete_attachment(attachment)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RequestActionView(RequestMixin, APIView):
    """Actions du cycle de vie : publish, cancel, start, complete."""

    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=CancelSerializer, responses={200: OwnerServiceRequestSerializer})
    def post(self, request, pk):
        obj = self.get_request_object(pk, owner_only=self.action_name != "start")
        with transaction.atomic():
            obj = (
                ServiceRequest.objects.select_for_update(of=("self",))
                .select_related("client", "provider__user")
                .get(pk=obj.pk)
            )
            if self.action_name == "publish":
                services.publish(obj, request.user)
            elif self.action_name == "cancel":
                serializer = CancelSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                services.cancel(obj, request.user, serializer.validated_data["reason"])
            elif self.action_name == "start":
                services.start(obj, request.user)
            elif self.action_name == "complete":
                services.complete(obj, request.user)
        return self.respond(obj)


class RequestEventsView(RequestMixin, APIView):
    """Historique : client, prestataire retenu et administrateurs uniquement."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: EventSerializer(many=True)})
    def get(self, request, pk):
        obj = self.get_request_object(pk)
        if not (
            obj.client_id == request.user.pk
            or request.user.is_platform_admin
            or services.is_provider(request.user, obj)
        ):
            raise PermissionDenied("L'historique est réservé au client et au prestataire retenu.")
        return Response(EventSerializer(obj.events.select_related("actor"), many=True).data)


class AttachmentUploadView(RequestMixin, APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        request=inline_serializer("RequestAttachmentUpload", {"file": serializers.FileField()}),
        responses={201: RequestAttachmentSerializer},
        summary="Joindre une photo (JPG, PNG, WebP) ou un document PDF",
    )
    def post(self, request, pk):
        obj = self.get_request_object(pk, owner_only=True)
        attachment = services.add_attachment(obj, request.FILES.get("file"))
        return Response(RequestAttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)


class AttachmentDetailView(RequestMixin, APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, pk, attachment_id):
        obj = self.get_request_object(pk, owner_only=True)
        services.delete_attachment(get_object_or_404(ServiceRequestAttachment, pk=attachment_id, request=obj))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AttachmentDownloadView(RequestMixin, APIView):
    """Téléchargement d'une pièce jointe par les seules personnes autorisées à voir la demande."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk, attachment_id):
        obj = self.get_request_object(pk)
        attachment = get_object_or_404(ServiceRequestAttachment, pk=attachment_id, request=obj)
        response = FileResponse(
            attachment.file.open("rb"),
            as_attachment=False,
            filename=attachment.original_name,
            content_type=attachment.content_type or mimetypes.guess_type(attachment.file.name)[0],
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response
