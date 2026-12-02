"""
Modération centralisée : un registre de « cibles » (profils, formations, offres, missions, demandes, avis) avec,
pour chacune, les actions réellement disponibles. Chaque action réutilise le service du module concerné
(aucune logique dupliquée) et est journalisée.

Les messages signalés ne passent pas ici : leur lecture reste soumise à la procédure auditée de l'administration
(signalement ouvert, administrateur de plateforme, journal d'audit).
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import NotFound, ValidationError

from apps.domestic import services as domestic_services
from apps.domestic.models import DomesticOffer
from apps.feed import services as feed_services
from apps.feed.models import PostComment
from apps.housing import services as housing_services
from apps.housing.models import Property
from apps.jobs import services as job_services
from apps.jobs.models import Opportunity
from apps.marketplace import services as marketplace_services
from apps.marketplace.models import Listing
from apps.portfolios import services as portfolio_services
from apps.portfolios.models import PortfolioItem
from apps.profiles import services as profile_services
from apps.profiles.models import ProfessionalProfile
from apps.reviews import services as review_services
from apps.reviews.models import Review
from apps.services import services as request_services
from apps.services.models import ServiceRequest
from apps.training import services as training_services
from apps.training.models import Training

from .models import AuditLog


@dataclass(frozen=True)
class Target:
    key: str
    label: str
    model: type
    title: Callable
    status: Callable
    actions: dict[str, Callable]  # nom → fonction(obj, admin, reason)
    pending: tuple = ()  # statuts « en attente de validation »
    pending_filter: dict | None = None


def _profile_title(obj):
    return obj.public_name or str(obj)


TARGETS: dict[str, Target] = {
    "training": Target(
        "training",
        "Formation",
        Training,
        lambda o: o.title,
        lambda o: o.get_status_display(),
        {
            "approve": lambda o, a, r: training_services.approve(o, a),
            "refuse": lambda o, a, r: training_services.reject_review(o, a, r),
            "hide": lambda o, a, r: training_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: training_services.admin_restore(o, a),
        },
        pending_filter={"status": "PENDING_REVIEW"},
    ),
    "opportunity": Target(
        "opportunity",
        "Offre ou mission",
        Opportunity,
        lambda o: o.title,
        lambda o: o.get_status_display(),
        {
            "approve": lambda o, a, r: job_services.approve(o, a),
            "refuse": lambda o, a, r: job_services.reject_review(o, a, r),
            "hide": lambda o, a, r: job_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: job_services.admin_restore(o, a),
        },
        pending_filter={"status": "PENDING_REVIEW"},
    ),
    "listing": Target(
        "listing",
        "Annonce",
        Listing,
        lambda o: o.title,
        lambda o: o.get_status_display(),
        {
            "hide": lambda o, a, r: marketplace_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: marketplace_services.admin_restore(o, a),
        },
    ),
    "property": Target(
        "property",
        "Logement",
        Property,
        lambda o: o.title,
        lambda o: o.get_status_display(),
        {
            "hide": lambda o, a, r: housing_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: housing_services.admin_restore(o, a),
        },
    ),
    "portfolio_item": Target(
        "portfolio_item",
        "Publication du fil",
        PortfolioItem,
        lambda o: o.title,
        lambda o: "Masquée" if o.suspended_by_admin else "Visible",
        {
            "hide": lambda o, a, r: portfolio_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: portfolio_services.admin_restore(o, a),
        },
    ),
    "post_comment": Target(
        "post_comment",
        "Commentaire",
        PostComment,
        lambda o: o.body[:80],
        lambda o: "Masqué" if o.is_hidden else "Visible",
        {
            "hide": lambda o, a, r: feed_services.admin_hide_comment(o, a, r),
            "restore": lambda o, a, r: feed_services.admin_restore_comment(o, a),
        },
    ),
    "domestic_offer": Target(
        "domestic_offer",
        "Fiche d'aide à domicile",
        DomesticOffer,
        lambda o: o.display_name,
        lambda o: o.get_status_display(),
        {
            "hide": lambda o, a, r: domestic_services.admin_suspend(o, a, r),
            "restore": lambda o, a, r: domestic_services.admin_restore(o, a),
        },
    ),
    "service_request": Target(
        "service_request",
        "Demande de services",
        ServiceRequest,
        lambda o: o.title,
        lambda o: o.get_status_display(),
        {"hide": lambda o, a, r: request_services.moderate_remove(o, a, r)},
    ),
    "profile": Target(
        "profile",
        "Profil professionnel",
        ProfessionalProfile,
        _profile_title,
        lambda o: o.get_visibility_status_display(),
        {
            "hide": lambda o, a, r: profile_services.suspend(o, a, r),
            "restore": lambda o, a, r: profile_services.restore(o, a),
        },
    ),
    "review": Target(
        "review",
        "Avis",
        Review,
        lambda o: f"Avis {o.rating_overall}/5 — {o.professional}",
        lambda o: o.get_status_display(),
        {
            "hide": lambda o, a, r: review_services.set_visibility(o, a, True, r),
            "restore": lambda o, a, r: review_services.set_visibility(o, a, False, ""),
        },
    ),
}

PRIORITY = {"URGENT": 0, "HIGH": 1, "NORMAL": 2, "LOW": 3}
CATEGORY_PRIORITY = {"SCAM": "HIGH", "FRAUD": "HIGH", "FAKE_ORG": "HIGH", "FAKE_PROFILE": "HIGH", "ABUSE": "HIGH"}


def get_target(key: str) -> Target:
    target = TARGETS.get(key)
    if target is None:
        raise NotFound("Type de contenu inconnu.")
    return target


def get_object(key: str, object_id):
    target = get_target(key)
    try:
        obj = target.model.objects.filter(pk=object_id).first()
    except (ValueError, DjangoValidationError):
        obj = None
    if obj is None:
        raise NotFound("Contenu introuvable.")
    return target, obj


def run_action(key: str, object_id, action: str, admin, reason: str = "") -> object:
    target, obj = get_object(key, object_id)
    handler = target.actions.get(action)
    if handler is None:
        raise ValidationError({"action": [f"Action « {action} » indisponible pour ce type de contenu."]})
    if action in ("refuse", "hide") and not reason.strip():
        raise ValidationError({"reason": ["Un motif est obligatoire."]})
    handler(obj, admin, reason.strip())
    obj.refresh_from_db()
    return obj


def history(key: str, object_id) -> list[AuditLog]:
    target, obj = get_object(key, object_id)
    return list(
        AuditLog.objects.filter(target_type=target.model._meta.label, target_id=str(obj.pk))
        .select_related("actor")
        .order_by("-created_at")[:50]
    )
