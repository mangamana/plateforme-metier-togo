"""
API des propositions : /api/v1/proposals/…

Visibilité : une proposition n'est visible que de son auteur, du client de la demande et des
administrateurs (les autres reçoivent 404).
"""

import mimetypes

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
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

from . import services
from .models import Proposal
from .serializers import DecisionSerializer, ProposalSerializer, ProposalWriteSerializer

IsProfessional = HasRole.for_roles(RoleCode.PROFESSIONAL)

BASE = Proposal.objects.select_related("request__client", "professional__user", "professional__main_profession")


def visible_to(user):
    if user.is_platform_admin:
        return BASE
    return BASE.filter(Q(request__client=user) | Q(professional__user=user))


class ProposalMixin:
    def get_proposal(self, pk, *, role: str | None = None) -> Proposal:
        proposal = get_object_or_404(visible_to(self.request.user), pk=pk)
        user = self.request.user
        if role == "client" and proposal.request.client_id != user.pk:
            raise PermissionDenied("Seul le client peut effectuer cette action.")
        if role == "professional" and proposal.professional.user_id != user.pk:
            raise PermissionDenied("Seul l'auteur de la proposition peut effectuer cette action.")
        return proposal

    def respond(self, proposal, status_code=status.HTTP_200_OK):
        proposal = BASE.get(pk=proposal.pk)
        return Response(ProposalSerializer(proposal, context={"request": self.request}).data, status=status_code)


class ProposalListCreateView(generics.ListCreateAPIView):
    """
    GET  : `scope=sent` (mes propositions, professionnel) ou `scope=received` (propositions reçues, client) ;
           filtres `request` et `status`.
    POST : envoyer une proposition (professionnel avec profil publié).
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ProposalSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "proposal_create"

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(
        parameters=[
            OpenApiParameter("scope", str, enum=["sent", "received"]),
            OpenApiParameter("request", str, description="Identifiant de la demande"),
            OpenApiParameter("status", str, enum=Proposal.Status.values),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Proposal.objects.none()
        user, params = self.request.user, self.request.query_params
        scope = params.get("scope") or ("sent" if user.has_role(RoleCode.PROFESSIONAL) else "received")
        queryset = BASE.filter(professional__user=user) if scope == "sent" else BASE.filter(request__client=user)
        if request_id := params.get("request"):
            try:
                queryset = queryset.filter(request_id=request_id)
            except (ValueError, TypeError, DjangoValidationError):
                return queryset.none()
        if params.get("status") in Proposal.Status.values:
            queryset = queryset.filter(status=params["status"])
        return queryset.order_by("-created_at")

    @extend_schema(request=ProposalWriteSerializer, responses={201: ProposalSerializer})
    def post(self, request, *args, **kwargs):
        serializer = ProposalWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        request_id = data.pop("request")
        proposal = services.create_proposal(request.user, request_id, data)
        return Response(
            ProposalSerializer(BASE.get(pk=proposal.pk), context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProposalDetailView(ProposalMixin, APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ProposalSerializer})
    def get(self, request, pk):
        return self.respond(self.get_proposal(pk))

    @extend_schema(request=ProposalWriteSerializer, responses={200: ProposalSerializer})
    def patch(self, request, pk):
        proposal = self.get_proposal(pk, role="professional")
        serializer = ProposalWriteSerializer(proposal, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_proposal(proposal, request.user, dict(serializer.validated_data))
        return self.respond(proposal)


class ProposalDecisionView(ProposalMixin, APIView):
    """Actions : accept / reject (client), withdraw (auteur)."""

    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=DecisionSerializer, responses={200: ProposalSerializer})
    def post(self, request, pk):
        if self.action_name == "withdraw":
            proposal = self.get_proposal(pk, role="professional")
            with transaction.atomic():
                locked = (
                    Proposal.objects.select_for_update(of=("self",))
                    .select_related("request__client", "professional__user")
                    .get(pk=proposal.pk)
                )
                services.withdraw(locked, request.user)
            return self.respond(proposal)
        self.get_proposal(pk, role="client")
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if self.action_name == "accept":
            proposal = services.accept(pk, request.user)
        else:
            proposal = services.reject(pk, request.user, serializer.validated_data["note"])
        return self.respond(proposal)


class ProposalAttachmentView(ProposalMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        request=inline_serializer("ProposalAttachmentUpload", {"file": serializers.FileField()}),
        responses={200: ProposalSerializer},
        summary="Joindre un document (PDF, JPG, PNG, WebP) à ma proposition",
    )
    def post(self, request, pk):
        proposal = self.get_proposal(pk, role="professional")
        services.set_attachment(proposal, request.FILES.get("file"))
        return self.respond(proposal)

    @extend_schema(responses={(200, "application/octet-stream"): bytes}, summary="Télécharger la pièce jointe")
    def get(self, request, pk):
        proposal = self.get_proposal(pk)
        if not proposal.attachment:
            raise NotFound("Aucune pièce jointe.")
        response = FileResponse(
            proposal.attachment.open("rb"),
            filename=proposal.attachment_name or "piece-jointe",
            content_type=mimetypes.guess_type(proposal.attachment.name)[0] or "application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response

    @extend_schema(responses={200: ProposalSerializer})
    def delete(self, request, pk):
        proposal = self.get_proposal(pk, role="professional")
        services.remove_attachment(proposal)
        return self.respond(proposal)
