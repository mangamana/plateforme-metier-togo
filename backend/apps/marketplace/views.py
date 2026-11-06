from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.messaging import services as messaging_services

from . import services
from .models import Listing, Reservation
from .serializers import (
    ListingSerializer,
    ListingWriteSerializer,
    ReservationCreateSerializer,
    ReservationSerializer,
)


def _visible(request, pk) -> Listing:
    """Une annonce publiée est publique ; sinon seul son propriétaire la voit (404 pour les autres)."""
    queryset = Listing.objects.select_related("category", "location", "owner")
    listing = get_object_or_404(queryset, pk=pk)
    mine = request.user.is_authenticated and listing.owner_id == request.user.pk
    if listing.status != Listing.Status.PUBLISHED and not mine:
        from rest_framework.exceptions import NotFound

        raise NotFound("Annonce introuvable.")
    return listing


class ListingListCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "listing_create"

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else super().get_throttles()

    @extend_schema(
        parameters=[
            OpenApiParameter(name, str)
            for name in ("q", "kind", "category", "condition", "region", "price_min", "price_max", "ordering")
        ],
        responses={200: ListingSerializer(many=True)},
    )
    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(services.search(request.query_params), request)
        return paginator.get_paginated_response(ListingSerializer(page, many=True, context={"request": request}).data)

    @extend_schema(request=ListingWriteSerializer, responses={201: ListingSerializer})
    def post(self, request):
        serializer = ListingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = services.create_listing(request.user, serializer.validated_data)
        return Response(ListingSerializer(listing, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MyListingsView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ListingSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Listing.objects.none()
        return Listing.objects.filter(owner=self.request.user).select_related("category", "location", "owner")


class ListingDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    @extend_schema(responses={200: ListingSerializer})
    def get(self, request, pk):
        return Response(ListingSerializer(_visible(request, pk), context={"request": request}).data)

    @extend_schema(request=ListingWriteSerializer, responses={200: ListingSerializer})
    def patch(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk, owner=request.user)
        serializer = ListingWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        listing = services.update_listing(listing, request.user, serializer.validated_data)
        return Response(ListingSerializer(listing, context={"request": request}).data)


class ListingActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=None, responses={200: ListingSerializer})
    def post(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk, owner=request.user)
        listing = getattr(services, self.action_name)(listing, request.user)
        return Response(ListingSerializer(listing, context={"request": request}).data)


class ListingCoverView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "media_upload"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer("ListingCover", {"image": serializers.ImageField()}),
        responses={200: ListingSerializer},
    )
    def post(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk, owner=request.user)
        services.set_cover(listing, request.user, request.FILES.get("image"))
        return Response(ListingSerializer(listing, context={"request": request}).data)


class AvailabilityView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        responses={200: inline_serializer("ListingAvailability", {"booked": serializers.ListField()})},
    )
    def get(self, request, pk):
        listing = _visible(request, pk)
        return Response(
            {
                "booked": [
                    {"start_date": r.start_date, "end_date": r.end_date} for r in services.accepted_ranges(listing)
                ]
            }
        )


class ListingReserveView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "listing_reserve"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=ReservationCreateSerializer, responses={201: ReservationSerializer})
    def post(self, request, pk):
        listing = get_object_or_404(Listing.objects.select_related("owner"), pk=pk)
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reservation = services.reserve(
            listing, request.user, data["start_date"], data["end_date"], data.get("message", "")
        )
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class ListingContactView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None, responses={200: inline_serializer("ListingContact", {"conversation": serializers.UUIDField()})}
    )
    def post(self, request, pk):
        listing = _visible(request, pk)
        conversation, created = messaging_services.start_listing_conversation(request.user, listing)
        return Response(
            {"conversation": str(conversation.pk)}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class ReservationListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ReservationSerializer

    @extend_schema(parameters=[OpenApiParameter("as", str, enum=["renter", "owner"])])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Reservation.objects.none()
        user = self.request.user
        queryset = Reservation.objects.select_related("listing__owner", "renter")
        if self.request.query_params.get("as") == "owner":
            return queryset.filter(listing__owner=user).order_by("-created_at")
        return queryset.filter(Q(renter=user)).order_by("-created_at")


class ReservationActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=None, responses={200: ReservationSerializer})
    def post(self, request, pk):
        reservation = getattr(services, self.action_name)(pk, request.user)
        return Response(ReservationSerializer(reservation).data)
