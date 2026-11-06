"""
API des avis : /api/v1/reviews/… et /api/v1/profiles/{slug}/reviews/ (public).

Les avis masqués par la modération n'apparaissent jamais publiquement ni dans les moyennes.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from apps.accounts.roles import RoleCode
from apps.profiles.models import ProfessionalProfile
from apps.profiles.reputation import reputation
from apps.profiles.services import is_publicly_visible

from . import services
from .models import Review
from .serializers import ReplySerializer, ReviewCreateSerializer, ReviewReportSerializer, ReviewSerializer

IsClient = HasRole.for_roles(RoleCode.CLIENT)
BASE = Review.objects.select_related("author", "request", "professional")
SORTS = {
    "recent": ("-created_at",),
    "best": ("-rating_overall", "-created_at"),
    "worst": ("rating_overall", "-created_at"),
}


def sorted_reviews(queryset, sort: str | None):
    return queryset.order_by(*SORTS.get(sort or "recent", SORTS["recent"]))


class ReviewListCreateView(generics.ListCreateAPIView):
    """
    GET  : `scope=received` (professionnel, avis publiés sur moi, + `rating`/`ordering`)
           ou `scope=given` (client, mes avis).
    POST : évaluer une prestation terminée (client).
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ReviewSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "review_create"

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(
        parameters=[
            OpenApiParameter("scope", str, enum=["received", "given"]),
            OpenApiParameter("ordering", str, enum=list(SORTS)),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        user, params = self.request.user, self.request.query_params
        if params.get("scope") == "given":
            queryset = BASE.filter(author=user)
        else:
            queryset = BASE.filter(professional__user=user, status=Review.Status.PUBLISHED)
        return sorted_reviews(queryset, params.get("ordering"))

    @extend_schema(request=ReviewCreateSerializer, responses={201: ReviewSerializer})
    def post(self, request, *args, **kwargs):
        if not request.user.has_role(RoleCode.CLIENT):
            return Response(
                {"code": "role_required", "message": "Le rôle « Client » est nécessaire pour évaluer."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        review = services.create_review(request.user, data.pop("request"), data)
        return Response(
            ReviewSerializer(BASE.get(pk=review.pk), context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class ReviewDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ReviewSerializer})
    def get(self, request, pk):
        review = get_object_or_404(BASE, pk=pk)
        visible = review.status == Review.Status.PUBLISHED or review.author_id == request.user.pk
        if not (visible or request.user.is_platform_admin):
            raise NotFound("Avis introuvable.")
        return Response(ReviewSerializer(review, context={"request": request}).data)


class ReviewReplyView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ReplySerializer, responses={200: ReviewSerializer})
    def post(self, request, pk):
        review = get_object_or_404(BASE, pk=pk, professional__user=request.user, status=Review.Status.PUBLISHED)
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.reply(review, request.user, serializer.validated_data["reply"])
        return Response(ReviewSerializer(review, context={"request": request}).data)


class ReviewReportView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "abuse_report"

    @extend_schema(request=ReviewReportSerializer, responses={201: None}, summary="Signaler un avis abusif")
    def post(self, request, pk):
        review = get_object_or_404(BASE, pk=pk, status=Review.Status.PUBLISHED)
        serializer = ReviewReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.report_review(request.user, review, **serializer.validated_data)
        return Response(
            {"detail": "Merci, votre signalement sera examiné par la modération."}, status=status.HTTP_201_CREATED
        )


class PublicProfileReviewsView(generics.ListAPIView):
    """Avis publiés d'un profil public : résumé + liste triable et paginée."""

    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ReviewSerializer

    @extend_schema(
        parameters=[OpenApiParameter("ordering", str, enum=list(SORTS))],
        responses=inline_serializer(
            "ReviewsPage", {"summary": serializers.DictField(), "results": ReviewSerializer(many=True)}
        ),
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_profile(self) -> ProfessionalProfile:
        profile = ProfessionalProfile.objects.select_related("user").filter(slug=self.kwargs["slug"]).first()
        if profile is None or not is_publicly_visible(profile):
            raise NotFound("Ce profil n'existe pas ou n'est pas publié.")
        return profile

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        queryset = BASE.filter(professional=self.get_profile(), status=Review.Status.PUBLISHED)
        return sorted_reviews(queryset, self.request.query_params.get("ordering"))

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["summary"] = reputation(self.get_profile())
        return response
