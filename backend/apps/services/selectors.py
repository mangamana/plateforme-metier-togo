"""Requêtes de lecture : demandes du client et demandes disponibles pour les professionnels."""

from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.utils import timezone

from .models import ServiceRequest

Status = ServiceRequest.Status

# Nombre de niveaux hiérarchiques cherchés sous une localité (région → préfecture → commune → quartier).
LOCATION_DEPTH = 4
URGENCY_RANK = Case(
    When(urgency="URGENT", then=Value(0)),
    When(urgency="HIGH", then=Value(1)),
    When(urgency="NORMAL", then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)
ORDERINGS = {
    "recent": ("-published_at", "-created_at"),
    "urgency": ("urgency_rank", "-published_at"),
    "desired_date": ("desired_date", "-published_at"),
    "budget": ("-budget_max", "-published_at"),
}


def with_counts(queryset):
    return queryset.annotate(
        proposals_count=Count("proposals", filter=Q(proposals__status__in=["PENDING", "ACCEPTED"]), distinct=True),
        conversations_count=Count("conversations", distinct=True),
    )


def location_filter(location_id: int, prefix: str = "location") -> Q:
    """Demandes situées dans la localité indiquée ou dans une de ses descendantes."""
    query = Q(**{f"{prefix}_id": location_id})
    path = prefix
    for _ in range(LOCATION_DEPTH - 1):
        path += "__parent"
        query |= Q(**{f"{path}_id": location_id})
    return query


def client_requests(user, status: str | None = None):
    queryset = ServiceRequest.objects.filter(client=user).select_related(
        "category", "profession", "specialty", "location", "provider__user", "review"
    )
    if status in ServiceRequest.Status.values:
        queryset = queryset.filter(status=status)
    return with_counts(queryset).order_by("-created_at")


def _int(params, name):
    value = params.get(name)
    return int(value) if value and str(value).isdigit() else None


def available_requests(user, params):
    """
    Demandes publiées et non expirées, hors celles de l'utilisateur lui-même.
    Filtres : category, profession, specialty, region (toute localité), budget_min / budget_max
    (chevauchement ; un budget non précisé reste affiché), urgency, q, matching, ordering.
    """
    queryset = ServiceRequest.objects.filter(status=Status.PUBLISHED, expires_at__gt=timezone.now()).exclude(
        client=user
    )
    queryset = queryset.select_related("category", "profession", "specialty", "location", "client")

    if category := _int(params, "category"):
        queryset = queryset.filter(category_id=category)
    if profession := _int(params, "profession"):
        queryset = queryset.filter(profession_id=profession)
    if specialty := _int(params, "specialty"):
        queryset = queryset.filter(specialty_id=specialty)
    if region := _int(params, "region"):
        queryset = queryset.filter(location_filter(region))
    if (budget_min := _int(params, "budget_min")) is not None:
        queryset = queryset.filter(Q(budget_max__gte=budget_min) | Q(budget_max__isnull=True))
    if (budget_max := _int(params, "budget_max")) is not None:
        queryset = queryset.filter(Q(budget_min__lte=budget_max) | Q(budget_min__isnull=True))
    if params.get("urgency") in ServiceRequest.Urgency.values:
        queryset = queryset.filter(urgency=params["urgency"])
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(Q(title__unaccent__icontains=text) | Q(description__unaccent__icontains=text))

    if params.get("matching") in ("1", "true", "True"):
        profile = getattr(user, "professional_profile", None)
        if profile is None:
            return queryset.none()
        professions = [
            p for p in [profile.main_profession_id, *profile.other_professions.values_list("pk", flat=True)] if p
        ]
        categories = set(profile.other_professions.values_list("category_id", flat=True)) | (
            {profile.main_profession.category_id} if profile.main_profession_id else set()
        )
        queryset = queryset.filter(
            Q(profession_id__in=professions) | Q(profession__isnull=True, category_id__in=categories)
        )

    ordering = ORDERINGS.get(params.get("ordering") or "recent", ORDERINGS["recent"])
    queryset = queryset.annotate(urgency_rank=URGENCY_RANK) if "urgency_rank" in ordering else queryset
    return with_counts(queryset).order_by(*ordering)
