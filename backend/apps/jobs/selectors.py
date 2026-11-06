"""Lectures : catalogue public, offres gérées, candidatures, statistiques, recherche de professionnels."""

from django.db.models import Count, Q
from django.utils import timezone

from apps.profiles.models import ProfessionalProfile
from apps.profiles.services import is_publicly_visible  # noqa: F401  (réexporté pour les vues)
from apps.services.selectors import location_filter

from .models import Interview, JobApplication, Opportunity

Status = Opportunity.Status
AppStatus = JobApplication.Status
PUBLIC_DETAIL_STATUSES = (Status.PUBLISHED, Status.FILLED, Status.EXPIRED)
ORDERINGS = {
    "recent": ("-published_at", "-created_at"),
    "deadline": ("application_deadline", "-published_at"),
    "start": ("start_date", "-published_at"),
    "compensation": ("-compensation_max", "-published_at"),
}


def base_queryset():
    return Opportunity.objects.select_related(
        "category", "profession", "location", "owner", "organization", "organization__owner"
    ).prefetch_related("skills")


def with_counts(queryset):
    return queryset.annotate(
        applications_total=Count("applications", distinct=True),
        pending_total=Count(
            "applications", filter=Q(applications__status__in=(AppStatus.SENT, AppStatus.UNDER_REVIEW)), distinct=True
        ),
        accepted_total=Count("applications", filter=Q(applications__status=AppStatus.ACCEPTED), distinct=True),
    )


def _int(params, name):
    value = params.get(name)
    return int(value) if value and str(value).isdigit() else None


def public_catalog(params, kind: str):
    """Catalogue : offres publiées de la famille demandée ; tous les filtres se combinent."""
    queryset = base_queryset().filter(status=Status.PUBLISHED, kind=kind)
    queryset = queryset.exclude(application_deadline__lt=timezone.localdate())
    text = (params.get("q") or "").strip()
    if text:
        by_skill = Opportunity.objects.filter(skills__name__unaccent__icontains=text).values("pk")
        queryset = queryset.filter(
            Q(title__unaccent__icontains=text)
            | Q(description__unaccent__icontains=text)
            | Q(profession__name__unaccent__icontains=text)
            | Q(category__name__unaccent__icontains=text)
            | Q(organization__organization_name__unaccent__icontains=text)
            | Q(pk__in=by_skill)
        )
    if (category := _int(params, "category")) is not None:
        queryset = queryset.filter(category_id=category)
    if (profession := _int(params, "profession")) is not None:
        queryset = queryset.filter(profession_id=profession)
    if (skill := _int(params, "skill")) is not None:
        queryset = queryset.filter(pk__in=Opportunity.objects.filter(skills__pk=skill).values("pk"))
    if params.get("opportunity_type") in Opportunity.OpportunityType.values:
        queryset = queryset.filter(opportunity_type=params["opportunity_type"])
    if params.get("work_mode") in Opportunity.WorkMode.values:
        queryset = queryset.filter(work_mode=params["work_mode"])
    if params.get("remote") in ("1", "true", "True"):
        queryset = queryset.filter(work_mode=Opportunity.WorkMode.REMOTE)
    if params.get("experience") in Opportunity.Experience.values:
        queryset = queryset.filter(experience=params["experience"])
    if params.get("urgent") in ("1", "true", "True"):
        queryset = queryset.filter(is_urgent=True)
    if (location := _int(params, "region") or _int(params, "location")) is not None:
        queryset = queryset.filter(location_filter(location))
    if (commune := _int(params, "commune")) is not None:
        queryset = queryset.filter(location_filter(commune))
    # Rémunération : chevauchement avec la fourchette demandée ; une offre « à discuter » reste affichée.
    if (minimum := _int(params, "compensation_min")) is not None:
        queryset = queryset.filter(Q(compensation_max__gte=minimum) | Q(compensation_max__isnull=True))
    if (maximum := _int(params, "compensation_max")) is not None:
        queryset = queryset.filter(Q(compensation_min__lte=maximum) | Q(compensation_min__isnull=True))
    if params.get("published_after"):
        queryset = queryset.filter(published_at__date__gte=params["published_after"])
    if params.get("organization"):
        queryset = queryset.filter(organization__slug=params["organization"])
    # Le besoin urgent est affiché distinctement mais ne modifie jamais le classement.
    return queryset.order_by(*ORDERINGS.get(params.get("ordering") or "recent", ORDERINGS["recent"]))


def managed(user):
    return with_counts(base_queryset().filter(Q(owner=user) | Q(organization__owner=user)).distinct())


def stats(opportunities) -> dict:
    ids = list(opportunities.values_list("pk", flat=True))
    apps = JobApplication.objects.filter(opportunity_id__in=ids)
    return {
        "published_offers": opportunities.filter(status=Status.PUBLISHED).count(),
        "total_offers": len(ids),
        "applications": apps.count(),
        "pending_applications": apps.filter(status__in=(AppStatus.SENT, AppStatus.UNDER_REVIEW)).count(),
        "shortlisted": apps.filter(status__in=(AppStatus.SHORTLISTED, AppStatus.INTERVIEW_PROPOSED)).count(),
        "accepted": apps.filter(status=AppStatus.ACCEPTED).count(),
        "upcoming_interviews": Interview.objects.filter(
            application__opportunity_id__in=ids,
            status__in=(Interview.Status.PROPOSED, Interview.Status.ACCEPTED),
            scheduled_at__gte=timezone.now(),
        ).count(),
        "filled_offers": opportunities.filter(status=Status.FILLED).count(),
    }


def professionals(params):
    """Professionnels visibles publiquement, filtrés par disponibilité (aucune donnée privée)."""
    queryset = ProfessionalProfile.objects.filter(
        visibility_status=ProfessionalProfile.Visibility.PUBLISHED, user__is_active=True
    ).select_related("main_profession", "region", "user")
    statuses = [
        s for s in (params.get("availability") or "").split(",") if s in ProfessionalProfile.Availability.values
    ]
    if statuses:
        queryset = queryset.filter(availability_status__in=statuses)
    if params.get("available_by"):
        queryset = queryset.filter(
            Q(availability_status__in=("AVAILABLE", "PART_TIME", "MISSIONS_ONLY"))
            | Q(availability_status="FROM_DATE", available_from__lte=params["available_by"])
        )
    if (profession := _int(params, "profession")) is not None:
        queryset = queryset.filter(Q(main_profession_id=profession) | Q(other_professions__pk=profession))
    if (skill := _int(params, "skill")) is not None:
        queryset = queryset.filter(skills__skill_id=skill)
    if (region := _int(params, "region")) is not None:
        queryset = queryset.filter(region_id=region)
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(professional_title__unaccent__icontains=text)
            | Q(short_description__unaccent__icontains=text)
            | Q(main_profession__name__unaccent__icontains=text)
        )
    return queryset.distinct().order_by("-availability_updated_at", "-updated_at")
