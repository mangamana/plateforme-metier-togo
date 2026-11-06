"""Lectures : catalogue public, formations gérées, candidatures, statistiques."""

from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.utils import timezone

from apps.organizations.models import OrganizationProfile
from apps.services.selectors import location_filter

from .models import Training, TrainingApplication

Status = Training.Status
AppStatus = TrainingApplication.Status

STATUS_RANK = Case(
    When(status=Status.PUBLISHED, then=Value(0)),
    When(status=Status.IN_PROGRESS, then=Value(1)),
    default=Value(2),
    output_field=IntegerField(),
)
PRICE_ORDER = {"price_asc": ("price", "start_date"), "price_desc": ("-price", "start_date")}
SORT_HELP = ["relevance", "start", "recent", "price_asc", "price_desc"]


def with_seats(queryset):
    return queryset.annotate(
        accepted_total=Count("applications", filter=Q(applications__status=AppStatus.ACCEPTED), distinct=True)
    )


def base_queryset():
    return Training.objects.select_related(
        "category", "profession", "location", "trainer", "organization", "owner"
    ).prefetch_related("skills")


def _int(params, name):
    value = params.get(name)
    return int(value) if value and str(value).isdigit() else None


def public_catalog(params):
    """Catalogue : formations publiées ou complètes ; tous les filtres se combinent."""
    queryset = with_seats(base_queryset().filter(status__in=(Status.PUBLISHED, Status.FULL)))
    text = (params.get("q") or "").strip()
    if text:
        by_skill = Training.objects.filter(skills__name__unaccent__icontains=text).values("pk")
        queryset = queryset.filter(
            Q(title__unaccent__icontains=text)
            | Q(description__unaccent__icontains=text)
            | Q(profession__name__unaccent__icontains=text)
            | Q(category__name__unaccent__icontains=text)
            | Q(organization__organization_name__unaccent__icontains=text)
            | Q(trainer__first_name__unaccent__icontains=text)
            | Q(trainer__last_name__unaccent__icontains=text)
            | Q(pk__in=by_skill)
        )
    if (category := _int(params, "category")) is not None:
        queryset = queryset.filter(category_id=category)
    if (profession := _int(params, "profession")) is not None:
        queryset = queryset.filter(profession_id=profession)
    if (skill := _int(params, "skill")) is not None:
        queryset = queryset.filter(pk__in=Training.objects.filter(skills__pk=skill).values("pk"))
    if params.get("level") in Training.Level.values:
        queryset = queryset.filter(level=params["level"])
    if params.get("training_type") in Training.TrainingType.values:
        queryset = queryset.filter(training_type=params["training_type"])
    if params.get("modality") in Training.Modality.values:
        queryset = queryset.filter(modality=params["modality"])
    if (location := _int(params, "region") or _int(params, "location")) is not None:
        queryset = queryset.filter(location_filter(location))
    if (commune := _int(params, "commune")) is not None:
        queryset = queryset.filter(location_filter(commune))
    if params.get("free") in ("1", "true", "True"):
        queryset = queryset.filter(price=0)
    if (price_min := _int(params, "price_min")) is not None:
        queryset = queryset.filter(price__gte=price_min)
    if (price_max := _int(params, "price_max")) is not None:
        queryset = queryset.filter(price__lte=price_max)
    if params.get("start_after"):
        queryset = queryset.filter(start_date__gte=params["start_after"])
    if params.get("start_before"):
        queryset = queryset.filter(start_date__lte=params["start_before"])
    if params.get("organization"):
        queryset = queryset.filter(organization__slug=params["organization"])
    if params.get("trainer"):
        queryset = queryset.filter(trainer_id=params["trainer"])

    ordering = params.get("ordering") or "relevance"
    if ordering in PRICE_ORDER:
        return queryset.order_by(*PRICE_ORDER[ordering])
    if ordering == "recent":
        return queryset.order_by("-published_at", "-created_at")
    if ordering == "start":
        return queryset.order_by("start_date", "-published_at")
    # Pertinence : titre correspondant d'abord, puis places disponibles, puis début le plus proche.
    queryset = queryset.annotate(rank=STATUS_RANK)
    if text:
        queryset = queryset.annotate(
            title_match=Case(
                When(title__unaccent__icontains=text, then=Value(0)), default=Value(1), output_field=IntegerField()
            )
        )
        return queryset.order_by("title_match", "rank", "start_date", "-published_at")
    return queryset.order_by("rank", "start_date", "-published_at")


def managed_trainings(user):
    """Formations que l'utilisateur crée, anime ou gère au nom de son centre."""
    return with_seats(base_queryset().filter(Q(owner=user) | Q(trainer=user) | Q(organization__owner=user)).distinct())


def is_visible_to_public(training: Training) -> bool:
    return training.status in (Status.PUBLISHED, Status.FULL, Status.IN_PROGRESS, Status.COMPLETED)


def stats(trainings) -> dict:
    """Statistiques d'un formateur ou d'un centre (calculées à partir des données réelles)."""
    ids = list(trainings.values_list("pk", flat=True))
    apps = TrainingApplication.objects.filter(training_id__in=ids)
    return {
        "published_trainings": trainings.filter(status__in=(Status.PUBLISHED, Status.FULL)).count(),
        "total_trainings": len(ids),
        "applications": apps.count(),
        "pending_applications": apps.filter(status__in=(AppStatus.PENDING, AppStatus.UNDER_REVIEW)).count(),
        "accepted_learners": apps.filter(status=AppStatus.ACCEPTED).values("learner").distinct().count(),
        "completed_trainings": trainings.filter(status=Status.COMPLETED).count(),
        "in_progress_trainings": trainings.filter(status=Status.IN_PROGRESS).count(),
    }


def public_centers():
    return (
        OrganizationProfile.objects.filter(
            is_active=True, organization_type=OrganizationProfile.OrganizationType.TRAINING_CENTER
        )
        .annotate(
            open_trainings=Count(
                "trainings", filter=Q(trainings__status__in=(Status.PUBLISHED, Status.FULL)), distinct=True
            )
        )
        .select_related("location")
    )


def upcoming(queryset):
    return queryset.filter(Q(start_date__gte=timezone.localdate()) | Q(start_date__isnull=True))
