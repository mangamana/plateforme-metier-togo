"""
Signalements : dépôt par les utilisateurs (contenus non couverts par un module) et vue unifiée pour l'administration.

Les signalements déjà gérés par les modules (profils, conversations, avis, formations) restent dans leurs tables ;
l'administration les consulte et les traite au même endroit. Un utilisateur ne voit jamais les signalements
d'autrui : il ne peut consulter que l'état des siens.
"""

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.exceptions import Conflict
from apps.domestic.models import DomesticOffer
from apps.feed.models import PostComment
from apps.housing.models import Property
from apps.jobs.models import Opportunity
from apps.marketplace.models import Listing
from apps.messaging.models import UserReport
from apps.organizations.models import OrganizationProfile
from apps.portfolios.models import PortfolioItem
from apps.profiles.models import ProfileReport
from apps.reviews.models import ReviewReport
from apps.services import services as request_services
from apps.services.models import ServiceRequest
from apps.training.models import TrainingReport

from .models import ContentReport
from .services import record

PRIORITY_ORDER = {"URGENT": 0, "HIGH": 1, "NORMAL": 2, "LOW": 3}
HIGH_CATEGORIES = {"SCAM", "FAKE_ORG", "ABUSE", "FRAUD", "FAKE_PROFILE"}
SOURCES = ("content", "profile", "user", "review", "training")
LEGACY_STATUS = {"OPEN": "OPEN", "REVIEWED": "RESOLVED", "DISMISSED": "DISMISSED"}
UNIFIED_TO_LEGACY = {"OPEN": "OPEN", "IN_REVIEW": "OPEN", "RESOLVED": "REVIEWED", "DISMISSED": "DISMISSED"}


def _visible_target(user, target_type: str, target_id: str):
    try:
        if target_type == "opportunity":
            obj = Opportunity.objects.filter(pk=target_id, status__in=("PUBLISHED", "FILLED", "EXPIRED")).first()
        elif target_type == "service_request":
            obj = ServiceRequest.objects.filter(pk=target_id).first()
            if obj is not None and not request_services.can_view_request(user, obj):
                obj = None
        elif target_type == "organization":
            obj = OrganizationProfile.objects.filter(pk=target_id, is_active=True).first()
        elif target_type == "listing":
            obj = Listing.objects.filter(pk=target_id, status="PUBLISHED").first()
        elif target_type == "property":
            obj = Property.objects.filter(pk=target_id, status="PUBLISHED").first()
        elif target_type == "domestic_offer":
            obj = DomesticOffer.objects.filter(pk=target_id, status="PUBLISHED").first()
        elif target_type == "post_comment":
            obj = PostComment.objects.filter(pk=target_id, is_hidden=False).first()
        elif target_type == "portfolio_item":
            obj = PortfolioItem.objects.filter(
                pk=target_id,
                visibility_status="PUBLIC",
                suspended_by_admin=False,
                profile__visibility_status="PUBLISHED",
            ).first()
        else:
            raise ValidationError({"target_type": ["Type de contenu non signalable ici."]})
    except (ValueError, TypeError):
        obj = None
    if obj is None:
        raise NotFound("Contenu introuvable.")
    return obj


def submit(user, target_type: str, target_id: str, category: str, description: str = "") -> ContentReport:
    obj = _visible_target(user, target_type, str(target_id))
    if target_type in ("opportunity", "listing", "property", "domestic_offer") and obj.owner_id == user.pk:
        raise ValidationError({"target_id": ["Vous ne pouvez pas signaler votre propre contenu."]})
    if target_type == "portfolio_item" and obj.profile.user_id == user.pk:
        raise ValidationError({"target_id": ["Vous ne pouvez pas signaler votre propre contenu."]})
    if target_type == "post_comment" and obj.author_id == user.pk:
        raise ValidationError({"target_id": ["Vous ne pouvez pas signaler votre propre contenu."]})
    priority = "HIGH" if category in HIGH_CATEGORIES else "NORMAL"
    try:
        with transaction.atomic():
            report = ContentReport.objects.create(
                reporter=user,
                target_type=target_type,
                target_id=str(obj.pk),
                target_label=str(obj)[:200],
                category=category,
                description=description,
                priority=priority,
            )
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà signalé ce contenu.", code="already_reported") from exc
    reporters = ContentReport.objects.filter(
        target_type=target_type, target_id=str(obj.pk), status__in=("OPEN", "IN_REVIEW")
    ).count()
    if reporters >= 3:
        ContentReport.objects.filter(
            target_type=target_type, target_id=str(obj.pk), status__in=("OPEN", "IN_REVIEW")
        ).update(priority="URGENT")
    return report


def _name(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.phone_number


def _legacy(source: str, queryset, target_type: str, target):
    for report in queryset:
        target_obj = target(report)
        yield {
            "source": source,
            "id": str(report.pk),
            "target_type": target_type,
            "target_id": str(getattr(target_obj, "pk", "")),
            "target_label": str(target_obj)[:200] if target_obj is not None else "Contenu supprimé",
            "reporter": _name(report.reporter),
            "category": report.reason,
            "category_label": report.get_reason_display(),
            "description": report.details,
            "status": LEGACY_STATUS.get(report.status, report.status),
            "priority": "HIGH" if report.reason in HIGH_CATEGORIES else "NORMAL",
            "assigned_to": _name(report.handled_by) if report.handled_by_id else None,
            "decision": "",
            "internal_comment": "",
            "created_at": report.created_at,
        }


def collect(params) -> list[dict]:
    """Signalements de toutes les sources, normalisés ; filtres : source, status, category."""
    source = params.get("source") or ""
    items: list[dict] = []
    if source in ("", "content"):
        for report in ContentReport.objects.select_related("reporter", "assigned_to"):
            items.append(
                {
                    "source": "content",
                    "id": str(report.pk),
                    "target_type": report.target_type,
                    "target_id": report.target_id,
                    "target_label": report.target_label,
                    "reporter": _name(report.reporter),
                    "category": report.category,
                    "category_label": report.get_category_display(),
                    "description": report.description,
                    "status": report.status,
                    "priority": report.priority,
                    "assigned_to": _name(report.assigned_to) if report.assigned_to_id else None,
                    "decision": report.decision,
                    "internal_comment": report.internal_comment,
                    "created_at": report.created_at,
                }
            )
    if source in ("", "profile"):
        items += _legacy(
            "profile",
            ProfileReport.objects.select_related("reporter", "handled_by", "profile"),
            "profile",
            lambda r: r.profile,
        )
    if source in ("", "user"):
        items += _legacy(
            "user",
            UserReport.objects.select_related("reporter", "handled_by", "reported"),
            "user",
            lambda r: r.reported,
        )
    if source in ("", "review"):
        items += _legacy(
            "review",
            ReviewReport.objects.select_related("reporter", "handled_by", "review"),
            "review",
            lambda r: r.review,
        )
    if source in ("", "training"):
        items += _legacy(
            "training",
            TrainingReport.objects.select_related("reporter", "handled_by", "training"),
            "training",
            lambda r: r.training,
        )
    status, category = params.get("status") or "", params.get("category") or ""
    if status:
        items = [i for i in items if i["status"] == status]
    if category:
        items = [i for i in items if i["category"] == category]
    items.sort(key=lambda i: (PRIORITY_ORDER[i["priority"]], -i["created_at"].timestamp()))
    return items


def handle(
    source: str, report_id, admin, status: str, decision: str = "", comment: str = "", assign: bool = False
) -> None:
    if status not in ("OPEN", "IN_REVIEW", "RESOLVED", "DISMISSED"):
        raise ValidationError({"status": ["Statut inconnu."]})
    if source == "content":
        report = ContentReport.objects.filter(pk=report_id).first()
        if report is None:
            raise NotFound("Signalement introuvable.")
        report.status, report.decision, report.internal_comment = status, decision[:255], comment[:1000]
        if assign or report.assigned_to_id is None:
            report.assigned_to = admin
        report.handled_at = timezone.now() if status in ("RESOLVED", "DISMISSED") else None
        report.save()
    else:
        model = {"profile": ProfileReport, "user": UserReport, "review": ReviewReport, "training": TrainingReport}.get(
            source
        )
        if model is None:
            raise NotFound("Source de signalement inconnue.")
        report = model.objects.filter(pk=report_id).first()
        if report is None:
            raise NotFound("Signalement introuvable.")
        report.status = UNIFIED_TO_LEGACY[status]
        report.handled_by = admin
        report.handled_at = timezone.now() if status in ("RESOLVED", "DISMISSED") else None
        report.save(update_fields=["status", "handled_by", "handled_at"])
    record(
        "report.handled", target=report, actor=admin, source=source, status=status, decision=decision, comment=comment
    )


def reports_of(user):
    """Ce que voit l'auteur d'un signalement : l'état de SES signalements, jamais le commentaire interne."""
    return ContentReport.objects.filter(reporter=user).order_by("-created_at")


def target_report_counts(target_type: str) -> dict[str, int]:
    rows = (
        ContentReport.objects.filter(target_type=target_type, status__in=("OPEN", "IN_REVIEW"))
        .values("target_id")
        .annotate(n=Count("pk"))
    )
    return {row["target_id"]: row["n"] for row in rows}
