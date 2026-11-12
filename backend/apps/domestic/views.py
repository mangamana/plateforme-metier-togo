from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination

from . import services
from .models import SERVICES, DomesticOffer
from .serializers import OfferSerializer, OfferWriteSerializer


def _data(request, offer):
    return OfferSerializer(offer, context={"request": request}).data


class ServiceCatalogView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: inline_serializer("DomesticService", {"code": serializers.CharField()}, many=True)})
    def get(self, request):
        return Response([{"code": code, "label": label} for code, label in SERVICES])


class OfferListView(APIView):
    """Annuaire public : les fiches sont visibles de tous, les numéros seulement des membres vérifiés."""

    permission_classes = [AllowAny]
    throttle_scope = "directory_read"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        parameters=[OpenApiParameter(name, str) for name in ("q", "service", "availability", "type", "region")],
        responses={200: OfferSerializer(many=True)},
    )
    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(services.search(request.query_params), request)
        return paginator.get_paginated_response(OfferSerializer(page, many=True, context={"request": request}).data)


class OfferDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: OfferSerializer})
    def get(self, request, pk):
        offer = get_object_or_404(DomesticOffer.objects.select_related("location"), pk=pk)
        mine = request.user.is_authenticated and offer.owner_id == request.user.pk
        if offer.status != DomesticOffer.Status.PUBLISHED and not mine:
            raise NotFound("Fiche introuvable.")
        return Response(_data(request, offer))


class MyOfferView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OfferSerializer(allow_null=True)})
    def get(self, request):
        offer = DomesticOffer.objects.filter(owner=request.user).select_related("location").first()
        return Response(_data(request, offer) if offer else None)

    @extend_schema(request=OfferWriteSerializer, responses={200: OfferSerializer, 201: OfferSerializer})
    def put(self, request):
        existing = DomesticOffer.objects.filter(owner=request.user).exists()
        serializer = OfferWriteSerializer(data=request.data, partial=existing)
        serializer.is_valid(raise_exception=True)
        offer = services.save_offer(request.user, serializer.validated_data)
        return Response(_data(request, offer), status=status.HTTP_200_OK if existing else status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        services.withdraw(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyOfferActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(
        request=inline_serializer("OfferPublish", {"consent": serializers.BooleanField(required=False)}),
        responses={200: OfferSerializer},
    )
    def post(self, request):
        if self.action_name == "publish":
            offer = services.publish(request.user, request.data.get("consent") is True)
        else:
            offer = services.pause(request.user)
        return Response(_data(request, offer))
