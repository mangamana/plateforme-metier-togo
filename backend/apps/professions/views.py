"""
Référentiel public des métiers et compétences (lecture sans authentification),
et suggestions de métiers manquants (utilisateurs connectés).
"""

from django.contrib.postgres.search import TrigramSimilarity
from django.db.models import CharField, Count, F, Func, Q, Value
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import Profession, ProfessionCategory, Skill
from .serializers import (
    ProfessionCategorySerializer,
    ProfessionDetailSerializer,
    ProfessionSerializer,
    ProfessionSpecialtySerializer,
    ProfessionSuggestionSerializer,
    SkillSerializer,
)

SKILL_SEARCH_LIMIT = 20


class PublicReferentialMixin:
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = None


class CategoryListView(PublicReferentialMixin, generics.ListAPIView):
    serializer_class = ProfessionCategorySerializer

    def get_queryset(self):
        # Tri explicite : Django n'applique pas Meta.ordering aux requêtes avec agrégat (GROUP BY).
        return (
            ProfessionCategory.objects.filter(is_active=True)
            .annotate(profession_count=Count("professions", filter=Q(professions__is_active=True)))
            .order_by("display_order", "name")
        )


@extend_schema(
    parameters=[
        OpenApiParameter("category", int),
        OpenApiParameter("q", str, description="Recherche dans le nom et les synonymes (accents ignorés)"),
    ]
)
class ProfessionListView(PublicReferentialMixin, generics.ListAPIView):
    serializer_class = ProfessionSerializer

    def get_queryset(self):
        queryset = Profession.objects.filter(is_active=True, category__is_active=True).select_related("category")
        category = self.request.query_params.get("category")
        if category and category.isdigit():
            queryset = queryset.filter(category_id=int(category))
        query = (self.request.query_params.get("q") or "").strip()
        if query:
            synonyms_text = Func(F("synonyms"), Value(" "), function="array_to_string", output_field=CharField())
            queryset = queryset.annotate(synonyms_text=synonyms_text).filter(
                Q(name__unaccent__icontains=query) | Q(synonyms_text__unaccent__icontains=query)
            )
        return queryset


class ProfessionDetailView(PublicReferentialMixin, generics.RetrieveAPIView):
    serializer_class = ProfessionDetailSerializer
    queryset = Profession.objects.filter(is_active=True).select_related("category")


class ProfessionSpecialtyListView(PublicReferentialMixin, generics.ListAPIView):
    serializer_class = ProfessionSpecialtySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Profession.objects.none()
        profession = get_object_or_404(Profession, pk=self.kwargs["pk"], is_active=True)
        return profession.specialties.filter(is_active=True)


@extend_schema(
    parameters=[
        OpenApiParameter("q", str, description="Autocomplétion (2 caractères minimum, tolérante aux fautes)"),
        OpenApiParameter("profession", int, description="Compétences associées à un métier"),
    ]
)
class SkillListView(generics.ListAPIView):
    """
    Compétences validées (et, pour un utilisateur connecté, celles qu'il a lui-même proposées).
    Avec `q`, tri par similarité (pg_trgm) pour proposer l'existant plutôt qu'un doublon.
    """

    permission_classes = [AllowAny]
    serializer_class = SkillSerializer
    pagination_class = None

    def get_queryset(self):
        visible = Q(status=Skill.Status.VALIDATED)
        if self.request.user.is_authenticated:
            visible |= Q(created_by=self.request.user)
        queryset = Skill.objects.filter(visible, is_active=True)

        profession = self.request.query_params.get("profession")
        if profession and profession.isdigit():
            queryset = queryset.filter(professions__id=int(profession))

        query = (self.request.query_params.get("q") or "").strip()
        if len(query) >= 2:
            queryset = (
                queryset.annotate(similarity=TrigramSimilarity("name", query))
                .filter(Q(name__unaccent__icontains=query) | Q(similarity__gt=0.3))
                .order_by("-similarity", "name")
            )
        return queryset.distinct()[:SKILL_SEARCH_LIMIT] if query else queryset.distinct()


class ProfessionSuggestionCreateView(generics.CreateAPIView):
    """Signaler un métier manquant (examiné par l'administration)."""

    permission_classes = [IsAuthenticated]
    serializer_class = ProfessionSuggestionSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "profession_suggestion"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
