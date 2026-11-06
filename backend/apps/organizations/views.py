"""API des organisations : /api/v1/organizations/… (propriétaire uniquement en phase 3)."""

from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .serializers import OrganizationSerializer


def organization_response(request, organization, status_code=status.HTTP_200_OK):
    organization.refresh_from_db()
    return Response(OrganizationSerializer(organization, context={"request": request}).data, status=status_code)


class OrganizationCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Créer le profil de mon organisation",
        request=OrganizationSerializer,
        responses={201: OrganizationSerializer},
    )
    def post(self, request):
        serializer = OrganizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = services.create_organization(request.user, serializer.validated_data)
        return organization_response(request, organization, status.HTTP_201_CREATED)


class MyOrganizationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Mon organisation", responses={200: OrganizationSerializer})
    def get(self, request):
        return organization_response(request, services.get_own_organization(request.user))

    @extend_schema(
        summary="Modifier mon organisation", request=OrganizationSerializer, responses={200: OrganizationSerializer}
    )
    def patch(self, request):
        organization = services.get_own_organization(request.user)
        serializer = OrganizationSerializer(organization, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_organization(organization, request.user, serializer.validated_data)
        return organization_response(request, organization)


class OrganizationImageView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        summary="Téléverser le logo ou l'image de couverture",
        request=inline_serializer(
            "OrganizationImage",
            {"kind": serializers.ChoiceField(choices=["logo", "cover"]), "file": serializers.FileField()},
        ),
        responses={200: OrganizationSerializer},
    )
    def post(self, request):
        organization = services.get_own_organization(request.user)
        services.set_image(organization, request.data.get("kind", "logo"), request.FILES.get("file"))
        return organization_response(request, organization)
