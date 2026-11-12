from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.messaging import services as messaging_services

from . import services
from .models import Property, VisitRequest
from .serializers import (
    PropertySerializer,
    PropertyWriteSerializer,
    VisitCreateSerializer,
    VisitSerializer,
)

RELATED = ("location", "owner")


def _queryset():
    return Property.objects.select_related(*RELATED).prefetch_related("photos")


def _visible(request, pk) -> Property:
    """Un logement publié est public ; sinon seul son propriétaire le voit (404 pour les autres)."""
    prop = get_object_or_404(_queryset(), pk=pk)
    mine = request.user.is_authenticated and prop.owner_id == request.user.pk
    if prop.status != Property.Status.PUBLISHED and not mine:
        raise NotFound("Logement introuvable.")
    return prop


def _data(request, prop):
    return PropertySerializer(prop, context={"request": request}).data


class PropertyListCreateView(APIView):
    throttle_scope = "listing_create"

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else super().get_throttles()

    @extend_schema(
        parameters=[
            OpenApiParameter(name, str)
            for name in (
                "q",
                "offer",
                "type",
                "region",
                "price_min",
                "price_max",
                "bedrooms_min",
                "furnished",
                "ordering",
            )
        ],
        responses={200: PropertySerializer(many=True)},
    )
    def get(self, request):
        paginator = StandardPagination()
        queryset = services.search(request.query_params).prefetch_related("photos")
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(PropertySerializer(page, many=True, context={"request": request}).data)

    @extend_schema(request=PropertyWriteSerializer, responses={201: PropertySerializer})
    def post(self, request):
        serializer = PropertyWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        prop = services.create_property(request.user, serializer.validated_data)
        return Response(_data(request, prop), status=status.HTTP_201_CREATED)


class MyPropertiesView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PropertySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Property.objects.none()
        return _queryset().filter(owner=self.request.user)


class PropertyDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    @extend_schema(responses={200: PropertySerializer})
    def get(self, request, pk):
        return Response(_data(request, _visible(request, pk)))

    @extend_schema(request=PropertyWriteSerializer, responses={200: PropertySerializer})
    def patch(self, request, pk):
        prop = get_object_or_404(_queryset(), pk=pk, owner=request.user)
        serializer = PropertyWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(_data(request, services.update_property(prop, request.user, serializer.validated_data)))


class PropertyActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=None, responses={200: PropertySerializer})
    def post(self, request, pk):
        prop = get_object_or_404(_queryset(), pk=pk, owner=request.user)
        return Response(_data(request, getattr(services, self.action_name)(prop, request.user)))


class PhotoUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "media_upload"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer("PropertyPhotoUpload", {"image": serializers.ImageField()}),
        responses={201: PropertySerializer},
    )
    def post(self, request, pk):
        prop = get_object_or_404(_queryset(), pk=pk, owner=request.user)
        services.add_photo(prop, request.user, request.FILES.get("image"))
        prop = _queryset().get(pk=pk)
        return Response(_data(request, prop), status=status.HTTP_201_CREATED)


class PhotoDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: PropertySerializer})
    def delete(self, request, pk, photo_id):
        prop = get_object_or_404(_queryset(), pk=pk, owner=request.user)
        services.remove_photo(prop, request.user, photo_id)
        return Response(_data(request, _queryset().get(pk=pk)))


class VisitCreateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "listing_reserve"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=VisitCreateSerializer, responses={201: VisitSerializer})
    def post(self, request, pk):
        prop = get_object_or_404(Property.objects.select_related("owner"), pk=pk)
        serializer = VisitCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        visit = services.request_visit(prop, request.user, data["scheduled_at"], data.get("message", ""))
        return Response(VisitSerializer(visit, context={"request": request}).data, status=status.HTTP_201_CREATED)


class ContactView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None, responses={200: inline_serializer("PropertyContact", {"conversation": serializers.UUIDField()})}
    )
    def post(self, request, pk):
        conversation, created = messaging_services.start_property_conversation(request.user, _visible(request, pk))
        return Response(
            {"conversation": str(conversation.pk)}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class VisitListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VisitSerializer

    @extend_schema(parameters=[OpenApiParameter("as", str, enum=["visitor", "owner"])])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return VisitRequest.objects.none()
        queryset = VisitRequest.objects.select_related("property__owner", "visitor")
        if self.request.query_params.get("as") == "owner":
            return queryset.filter(property__owner=self.request.user).order_by("-created_at")
        return queryset.filter(visitor=self.request.user).order_by("-created_at")


class VisitActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(
        request=inline_serializer("VisitDecision", {"note": serializers.CharField(required=False)}),
        responses={200: VisitSerializer},
    )
    def post(self, request, pk):
        action = getattr(services, self.action_name)
        if self.action_name == "cancel_visit":
            visit = action(pk, request.user)
        else:
            visit = action(pk, request.user, str(request.data.get("note", "")))
        return Response(VisitSerializer(visit, context={"request": request}).data)
