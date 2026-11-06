"""
Statistiques du Super Dashboard. Tout est calculé en base, côté serveur, à partir des données réelles :
aucun chiffre n'est inventé ni mis en cache.
"""

from datetime import date, datetime, time, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.utils import timezone

from apps.accounts.models import Role, User, UserRole
from apps.jobs.models import JobApplication, Opportunity
from apps.messaging.models import UserReport
from apps.organizations.models import OrganizationProfile
from apps.profiles.models import ProfessionalProfile, ProfileReport
from apps.reviews.models import Review, ReviewReport
from apps.services.models import ServiceRequest
from apps.training.models import Training, TrainingApplication, TrainingReport

PERIODS = {
    "day": (TruncDay, timedelta(days=30)),
    "week": (TruncWeek, timedelta(weeks=12)),
    "month": (TruncMonth, timedelta(days=365)),
    "year": (TruncYear, timedelta(days=365 * 5)),
}


def resolve_period(params) -> tuple[str, datetime, datetime]:
    """Période demandée : `period` = day|week|month|year (granularité) et `start`/`end` (dates ISO) facultatifs."""
    granularity = params.get("period") if params.get("period") in PERIODS else "month"
    now = timezone.now()
    tz = timezone.get_current_timezone()

    def parse(value, end=False):
        try:
            parsed = date.fromisoformat(value)
        except (TypeError, ValueError):
            return None
        return timezone.make_aware(datetime.combine(parsed, time.max if end else time.min), tz)

    end = parse(params.get("end"), end=True) or now
    start = parse(params.get("start")) or (end - PERIODS[granularity][1])
    if start > end:
        start = end - PERIODS[granularity][1]
    return granularity, start, end


def series(queryset, field: str, granularity: str, start, end) -> list[dict]:
    trunc = PERIODS[granularity][0]
    rows = (
        queryset.filter(**{f"{field}__gte": start, f"{field}__lte": end})
        .annotate(bucket=trunc(field))
        .values("bucket")
        .annotate(total=Count("pk"))
        .order_by("bucket")
    )
    return [{"date": row["bucket"].date().isoformat(), "count": row["total"]} for row in rows]


def count_in(queryset, field: str, start, end) -> int:
    return queryset.filter(**{f"{field}__gte": start, f"{field}__lte": end}).count()


def dashboard(params) -> dict:
    granularity, start, end = resolve_period(params)
    active_users = User.objects.filter(is_active=True)
    role_counts = dict(
        UserRole.objects.filter(status="ACTIVE", user__is_active=True)
        .values_list("role__code")
        .annotate(total=Count("user", distinct=True))
    )
    open_reports = (
        ProfileReport.objects.filter(status="OPEN").count()
        + UserReport.objects.filter(status="OPEN").count()
        + ReviewReport.objects.filter(status="OPEN").count()
        + TrainingReport.objects.filter(status="OPEN").count()
    )
    from .models import ContentReport, VerificationRequest

    open_reports += ContentReport.objects.filter(status__in=("OPEN", "IN_REVIEW")).count()
    published_statuses = (Training.Status.PUBLISHED, Training.Status.FULL, Training.Status.IN_PROGRESS)

    regions = (
        ProfessionalProfile.objects.filter(visibility_status="PUBLISHED", region__isnull=False)
        .values("region__name")
        .annotate(total=Count("pk"))
        .order_by("-total")
    )
    return {
        "period": {"granularity": granularity, "start": start.date().isoformat(), "end": end.date().isoformat()},
        "totals": {
            "users": active_users.count(),
            "new_users": count_in(User.objects.all(), "date_joined", start, end),
            "professionals": role_counts.get("PROFESSIONAL", 0),
            "clients": role_counts.get("CLIENT", 0),
            "trainers": role_counts.get("TRAINER", 0),
            "training_centers": OrganizationProfile.objects.filter(
                is_active=True, organization_type=OrganizationProfile.OrganizationType.TRAINING_CENTER
            ).count(),
            "companies": OrganizationProfile.objects.filter(is_active=True)
            .exclude(organization_type=OrganizationProfile.OrganizationType.TRAINING_CENTER)
            .count(),
            "trainings_published": Training.objects.filter(status__in=published_statuses).count(),
            "jobs_published": Opportunity.objects.filter(kind="JOB", status="PUBLISHED").count(),
            "missions_published": Opportunity.objects.filter(kind="MISSION", status="PUBLISHED").count(),
            "service_requests": ServiceRequest.objects.exclude(status="DRAFT").count(),
            "applications": JobApplication.objects.count() + TrainingApplication.objects.count(),
            "reviews_published": Review.objects.filter(status="PUBLISHED").count(),
            "open_reports": open_reports,
            "pending_verifications": VerificationRequest.objects.filter(
                status__in=("PENDING", "IN_REVIEW", "INFO_REQUESTED")
            ).count(),
            "pending_moderation": Training.objects.filter(status="PENDING_REVIEW").count()
            + Opportunity.objects.filter(status="PENDING_REVIEW").count(),
        },
        "charts": {
            "registrations": series(User.objects.all(), "date_joined", granularity, start, end),
            "trainings": series(Training.objects.exclude(status="DRAFT"), "created_at", granularity, start, end),
            "opportunities": series(Opportunity.objects.exclude(status="DRAFT"), "created_at", granularity, start, end),
            "service_requests": series(
                ServiceRequest.objects.exclude(status="DRAFT"), "created_at", granularity, start, end
            ),
            "applications": series(JobApplication.objects.all(), "created_at", granularity, start, end),
            "profiles_by_role": [
                {"role": role.code, "label": role.name, "count": role_counts.get(role.code, 0)}
                for role in Role.objects.filter(is_active=True).order_by("display_order")
            ],
            "professionals_by_region": [{"region": row["region__name"], "count": row["total"]} for row in regions],
        },
        "activity": {
            "new_requests": count_in(ServiceRequest.objects.exclude(status="DRAFT"), "created_at", start, end),
            "new_trainings": count_in(Training.objects.exclude(status="DRAFT"), "created_at", start, end),
            "new_opportunities": count_in(Opportunity.objects.exclude(status="DRAFT"), "created_at", start, end),
            "new_applications": count_in(JobApplication.objects.all(), "created_at", start, end)
            + count_in(TrainingApplication.objects.all(), "created_at", start, end),
            "new_reviews": count_in(Review.objects.all(), "created_at", start, end),
        },
    }


def user_activity(user) -> dict:
    """Résumé d'activité d'un compte (compteurs réels)."""
    return {
        "service_requests": ServiceRequest.objects.filter(client=user).exclude(status="DRAFT").count(),
        "job_applications": JobApplication.objects.filter(applicant=user).count(),
        "training_applications": TrainingApplication.objects.filter(learner=user).count(),
        "opportunities": Opportunity.objects.filter(owner=user).exclude(status="DRAFT").count(),
        "trainings": Training.objects.filter(owner=user).exclude(status="DRAFT").count(),
        "reviews_written": Review.objects.filter(author=user).count(),
        "reports_received": UserReport.objects.filter(reported=user).count()
        + ProfileReport.objects.filter(profile__user=user).count(),
        "reports_open": UserReport.objects.filter(reported=user, status="OPEN").count()
        + ProfileReport.objects.filter(profile__user=user, status="OPEN").count(),
    }


__all__ = ["dashboard", "resolve_period", "series", "user_activity", "Q"]
