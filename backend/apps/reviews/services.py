"""
Règles des avis.

Protection contre les manipulations :
- un avis exige une prestation TERMINÉE, issue d'une proposition réellement acceptée ;
- l'auteur est forcément le client de la demande, le professionnel forcément le prestataire retenu
  (jamais choisis par l'utilisateur) ;
- on ne peut pas évaluer sa propre activité ; un seul avis par prestation (contrainte en base) ;
- délai limité après la fin de la prestation ; numéro de téléphone vérifié ;
- un avis masqué par la modération n'entre plus dans la moyenne.
"""

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.administration.services import record
from apps.notifications import services as notifications
from apps.notifications.models import NotificationType
from apps.services.exceptions import InvalidTransition
from apps.services.models import ServiceRequest

from .models import Review, ReviewReport


def create_review(user, request_id, data: dict) -> Review:
    request = get_object_or_404(
        ServiceRequest.objects.select_related("provider__user", "client"), pk=request_id, client=user
    )  # la demande d'un autre n'existe pas pour l'utilisateur : 404
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    if request.status != ServiceRequest.Status.COMPLETED or request.provider_id is None:
        raise InvalidTransition("Vous ne pouvez évaluer qu'une prestation terminée.")
    if request.provider.user_id == user.pk:
        raise PermissionDenied("Vous ne pouvez pas évaluer votre propre activité.", code="own_activity")
    if request.completed_at < timezone.now() - timedelta(days=settings.REVIEW_WINDOW_DAYS):
        raise InvalidTransition(
            f"Le délai pour évaluer cette prestation ({settings.REVIEW_WINDOW_DAYS} jours) est dépassé."
        )
    try:
        with transaction.atomic():
            review = Review.objects.create(request=request, author=user, professional=request.provider, **data)
    except IntegrityError as exc:
        raise Conflict("Cette prestation a déjà été évaluée.", code="already_reviewed") from exc
    notifications.notify(
        request.provider.user,
        NotificationType.REVIEW_RECEIVED,
        "Nouvelle évaluation",
        f"Vous avez reçu {review.rating_overall}/5 pour « {request.title} ».",
        "/espace-professionnel/avis",
        {"review": str(review.pk)},
    )
    return review


def reply(review: Review, user, text: str) -> Review:
    if review.professional.user_id != user.pk:
        raise PermissionDenied("Seul le professionnel évalué peut répondre.")
    if review.reply:
        raise Conflict("Vous avez déjà répondu à cet avis.", code="already_replied")
    text = text.strip()
    if not text:
        raise ValidationError({"reply": ["Écrivez votre réponse."]})
    review.reply = text[:1000]
    review.replied_at = timezone.now()
    review.save(update_fields=["reply", "replied_at", "updated_at"])
    return review


def report_review(user, review: Review, reason: str, details: str = "") -> ReviewReport:
    if review.author_id == user.pk:
        raise PermissionDenied("Vous ne pouvez pas signaler votre propre avis.", code="own_review")
    try:
        with transaction.atomic():
            return ReviewReport.objects.create(review=review, reporter=user, reason=reason, details=details)
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà signalé cet avis.", code="already_reported") from exc


def set_visibility(review: Review, admin, hidden: bool, reason: str = "") -> Review:
    """Modération : masquer ou rétablir un avis (journalisé)."""
    review.status = Review.Status.HIDDEN if hidden else Review.Status.PUBLISHED
    review.moderated_by = admin
    review.moderated_at = timezone.now()
    review.moderation_reason = reason[:255]
    review.save(update_fields=["status", "moderated_by", "moderated_at", "moderation_reason", "updated_at"])
    record("review.hidden" if hidden else "review.restored", target=review, actor=admin, reason=reason)
    return review
