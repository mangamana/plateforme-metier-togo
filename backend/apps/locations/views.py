"""
Référentiel public des localités (lecture seule, sans authentification).

Le lookup `__unaccent` (recherche sans accents) est fourni par django.contrib.postgres.

Les listes « enfants » sont courtes et non paginées ; la recherche est limitée à 20 résultats.
"""

from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny

from .models import Location, LocationType
from .serializers import LocationSerializer

SEARCH_LIMIT = 20


def _int_param(request, name: str, required: bool = False) -> int | None:
    value = request.query_params.get(name)
    if value in (None, ""):
        if required:
            raise ValidationError({name: ["Paramètre obligatoire."]})
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValidationError({name: ["Identifiant invalide."]}) from exc


class _LocationList(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = LocationSerializer
    pagination_class = None

    def active(self):
        return Location.objects.filter(is_active=True).select_related("parent__parent__parent")

    def get_queryset(self):
        # Pendant la génération du schéma OpenAPI, aucun paramètre n'est fourni.
        if getattr(self, "swagger_fake_view", False):
            return Location.objects.none()
        return self.build_queryset()


@extend_schema(parameters=[OpenApiParameter("country", str, description="Code pays ISO (défaut TG)")])
class RegionListView(_LocationList):
    def build_queryset(self):
        country = self.request.query_params.get("country", "TG").upper()
        return self.active().filter(location_type=LocationType.REGION, country_code=country)


@extend_schema(parameters=[OpenApiParameter("region", int, required=True)])
class PrefectureListView(_LocationList):
    def build_queryset(self):
        region = _int_param(self.request, "region", required=True)
        return self.active().filter(location_type=LocationType.PREFECTURE, parent_id=region)


@extend_schema(parameters=[OpenApiParameter("prefecture", int, required=True)])
class CommuneListView(_LocationList):
    def build_queryset(self):
        prefecture = _int_param(self.request, "prefecture", required=True)
        return self.active().filter(location_type=LocationType.COMMUNE, parent_id=prefecture)


class ChildrenListView(_LocationList):
    """Enfants directs d'une localité (cantons, arrondissements, quartiers, villages…)."""

    def build_queryset(self):
        return self.active().filter(parent_id=self.kwargs["pk"])


@extend_schema(
    parameters=[
        OpenApiParameter("q", str, required=True, description="Au moins 2 caractères, accents ignorés"),
        OpenApiParameter("type", str, enum=LocationType.values),
        OpenApiParameter("within", int, description="Limiter à une région, préfecture ou commune"),
    ]
)
class LocationSearchView(_LocationList):
    def build_queryset(self):
        query = (self.request.query_params.get("q") or "").strip()
        if len(query) < 2:
            raise ValidationError({"q": ["Saisissez au moins 2 caractères."]})
        queryset = self.active().filter(name__unaccent__icontains=query)
        location_type = self.request.query_params.get("type")
        if location_type:
            if location_type not in LocationType.values:
                raise ValidationError({"type": ["Type de localité inconnu."]})
            queryset = queryset.filter(location_type=location_type)
        within = _int_param(self.request, "within")
        if within:
            # Jusqu'à 4 niveaux sous la localité de référence.
            queryset = queryset.filter(
                Q(parent_id=within)
                | Q(parent__parent_id=within)
                | Q(parent__parent__parent_id=within)
                | Q(parent__parent__parent__parent_id=within)
            )
        # Les noms commençant par la saisie d'abord.
        starts = list(queryset.filter(name__unaccent__istartswith=query)[:SEARCH_LIMIT])
        others = list(queryset.exclude(pk__in=[loc.pk for loc in starts])[: SEARCH_LIMIT - len(starts)])
        return starts + others


class LocationDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = LocationSerializer
    queryset = Location.objects.filter(is_active=True)
