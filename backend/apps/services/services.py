"""
Règles métier des demandes de services : création, modification, publication, annulation,
démarrage, fin, expiration et rappels. Les vues et le back-office appellent ces fonctions ;
aucune règle n'est dans les vues.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.accounts.roles import RoleCode
from apps.administration.services import record
from apps.core import files
from apps.notifications import services as notifications
from apps.notifications.models import NotificationType

from .exceptions import InvalidTransition
from .models import ServiceRequest, ServiceRequestAttachment, ServiceRequestEvent

Status = ServiceRequest.Status
Event = ServiceRequestEvent.Event

EDITABLE_STATUSES = {Status.DRAFT, Status.PUBLISHED}
CANCELLABLE_STATUSES = {Status.DRAFT, Status.PUBLISHED, Status.PROVIDER_SELECTED, Status.IN_PROGRESS}
# Champs dont la modification, après publication, prévient les professionnels ayant déjà répondu.
MATERIAL_FIELDS = {"title", "description", "budget_min", "budget_max", "desired_date", "location", "profession"}


def request_url(request: ServiceRequest, for_client: bool) -> str:
    return f"/mes-demandes/{request.pk}" if for_client else f"/demandes/{request.pk}"


def log_event(request, event, actor=None, note="", from_status="", to_status=""):
    return ServiceRequestEvent.objects.create(
        request=request, event=event, actor=actor, note=note[:255], from_status=from_status, to_status=to_status
    )


# --------------------------------------------------------------------------
# Droits de lecture
# --------------------------------------------------------------------------
def is_provider(user, request: ServiceRequest) -> bool:
    return bool(request.provider_id and request.provider.user_id == user.pk)


def can_view_request(user, request: ServiceRequest) -> bool:
    """Client, administrateur, prestataire retenu, professionnels ayant répondu, ou professionnel (demande publiée)."""
    if request.client_id == user.pk or user.is_platform_admin or is_provider(user, request):
        return True
    if request.proposals.filter(professional__user=user).exists():
        return True
    return (
        request.status == Status.PUBLISHED
        and (request.expires_at is None or request.expires_at > timezone.now())
        and user.has_role(RoleCode.PROFESSIONAL)
    )


# --------------------------------------------------------------------------
# Création et modification
# --------------------------------------------------------------------------
def create_request(user, data: dict) -> ServiceRequest:
    if not user.has_role(RoleCode.CLIENT):
        raise PermissionDenied("Le rôle « Client » est nécessaire pour publier une demande.", code="role_required")
    with transaction.atomic():
        request = ServiceRequest.objects.create(client=user, **data)
        log_event(request, Event.CREATED, user, to_status=request.status)
    return request


def update_request(request: ServiceRequest, actor, data: dict) -> ServiceRequest:
    if request.status not in EDITABLE_STATUSES:
        raise InvalidTransition("Cette demande ne peut plus être modifiée.")
    changed = {name for name, value in data.items() if getattr(request, name) != value}
    for name, value in data.items():
        setattr(request, name, value)
    request.save()
    if changed and request.status == Status.PUBLISHED:
        log_event(request, Event.UPDATED, actor, note="Champs : " + ", ".join(sorted(changed)))
        if changed & MATERIAL_FIELDS:
            for proposal in request.proposals.filter(status="PENDING").select_related("professional__user"):
                notifications.notify(
                    proposal.professional.user,
                    NotificationType.REQUEST_STATUS,
                    "Demande modifiée",
                    f"Le client a modifié sa demande « {request.title} ». Vérifiez votre proposition.",
                    request_url(request, for_client=False),
                    {"request": str(request.pk)},
                )
    return request


# --------------------------------------------------------------------------
# Publication et notification des professionnels concernés
# --------------------------------------------------------------------------
def matching_professionals(request: ServiceRequest):
    """Professionnels (profil publié, rôle actif) dont un métier correspond à la demande."""
    if request.profession_id:
        match = Q(professional_profile__main_profession_id=request.profession_id) | Q(
            professional_profile__other_professions=request.profession_id
        )
    else:
        match = Q(professional_profile__main_profession__category_id=request.category_id) | Q(
            professional_profile__other_professions__category_id=request.category_id
        )
    return (
        User.objects.filter(
            match,
            is_active=True,
            professional_profile__visibility_status="PUBLISHED",
            user_roles__role__code=RoleCode.PROFESSIONAL,
            user_roles__status=UserRole.Status.ACTIVE,
            user_roles__role__is_active=True,
        )
        .exclude(pk=request.client_id)
        .distinct()
    )


def publish(request: ServiceRequest, actor) -> ServiceRequest:
    if request.status != Status.DRAFT:
        raise InvalidTransition("Seul un brouillon peut être publié.")
    if not actor.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone pour publier.", code="phone_not_verified")
    if len(request.description.strip()) < 20:
        raise ValidationError({"description": ["Décrivez votre besoin en au moins 20 caractères avant de publier."]})
    now = timezone.now()
    request.status = Status.PUBLISHED
    request.published_at = now
    request.expires_at = now + timedelta(days=settings.REQUEST_VALIDITY_DAYS)
    request.save()
    log_event(request, Event.PUBLISHED, actor, from_status=Status.DRAFT, to_status=Status.PUBLISHED)
    where = request.location.path_label if request.location else request.location_text
    notifications.notify_many(
        matching_professionals(request),
        NotificationType.REQUEST_MATCH,
        f"Nouvelle demande : {request.title}",
        f"{request.category.name}" + (f" — {where}" if where else ""),
        request_url(request, for_client=False),
        {"request": str(request.pk)},
    )
    return request


# --------------------------------------------------------------------------
# Fermeture des propositions liées
# --------------------------------------------------------------------------
def close_pending_proposals(request: ServiceRequest, note: str, exclude_pk=None):
    """Clôture les propositions en attente (expirées) et prévient leurs auteurs."""
    pending = request.proposals.filter(status="PENDING").select_related("professional__user")
    if exclude_pk:
        pending = pending.exclude(pk=exclude_pk)
    closed = list(pending)
    request.proposals.filter(pk__in=[p.pk for p in closed]).update(
        status="EXPIRED", decided_at=timezone.now(), decision_note=note
    )
    return closed


# --------------------------------------------------------------------------
# Cycle de vie
# --------------------------------------------------------------------------
def select_provider(request: ServiceRequest, profile, amount: int, actor) -> None:
    """Appelé par l'acceptation d'une proposition (dans sa transaction)."""
    previous = request.status
    request.status = Status.PROVIDER_SELECTED
    request.provider = profile
    request.agreed_amount = amount
    request.selected_at = timezone.now()
    request.save()
    log_event(
        request, Event.PROVIDER_SELECTED, actor, note=profile.slug, from_status=previous, to_status=request.status
    )


def cancel(request: ServiceRequest, actor, reason: str = "") -> ServiceRequest:
    if request.status not in CANCELLABLE_STATUSES:
        raise InvalidTransition("Cette demande ne peut plus être annulée.")
    reason = reason.strip()
    if request.status in {Status.PROVIDER_SELECTED, Status.IN_PROGRESS} and not reason:
        raise ValidationError({"reason": ["Indiquez le motif de l'annulation."]})
    with transaction.atomic():
        previous = request.status
        request.status = Status.CANCELLED
        request.cancelled_at = timezone.now()
        request.cancel_reason = reason[:255]
        request.save()
        closed = close_pending_proposals(request, "Demande annulée par le client")
        log_event(request, Event.CANCELLED, actor, note=reason, from_status=previous, to_status=request.status)
    recipients = [p.professional.user for p in closed]
    if request.provider_id:
        recipients.append(request.provider.user)
    for user in recipients:
        notifications.notify(
            user,
            NotificationType.REQUEST_STATUS,
            "Demande annulée",
            f"La demande « {request.title} » a été annulée par le client.",
            request_url(request, for_client=False),
            {"request": str(request.pk)},
        )
    return request


def start(request: ServiceRequest, actor) -> ServiceRequest:
    if not is_provider(actor, request):
        raise PermissionDenied("Seul le prestataire retenu peut démarrer la prestation.")
    if request.status != Status.PROVIDER_SELECTED:
        raise InvalidTransition("La prestation ne peut être démarrée que juste après la sélection du prestataire.")
    request.status = Status.IN_PROGRESS
    request.started_at = timezone.now()
    request.save()
    log_event(request, Event.STARTED, actor, from_status=Status.PROVIDER_SELECTED, to_status=Status.IN_PROGRESS)
    notifications.notify(
        request.client,
        NotificationType.REQUEST_STATUS,
        "Prestation démarrée",
        f"{request.provider.public_name} a démarré « {request.title} ».",
        request_url(request, for_client=True),
        {"request": str(request.pk)},
    )
    return request


def complete(request: ServiceRequest, actor) -> ServiceRequest:
    if request.client_id != actor.pk:
        raise PermissionDenied("Seul le client peut confirmer la fin de la prestation.")
    if request.status not in {Status.PROVIDER_SELECTED, Status.IN_PROGRESS}:
        raise InvalidTransition("La prestation ne peut être terminée qu'après la sélection d'un prestataire.")
    previous = request.status
    request.status = Status.COMPLETED
    request.completed_at = timezone.now()
    request.save()
    log_event(request, Event.COMPLETED, actor, from_status=previous, to_status=Status.COMPLETED)
    notifications.notify(
        request.provider.user,
        NotificationType.REQUEST_STATUS,
        "Prestation terminée",
        f"Le client a confirmé la fin de « {request.title} ». Il peut maintenant vous évaluer.",
        request_url(request, for_client=False),
        {"request": str(request.pk)},
    )
    return request


def moderate_remove(request: ServiceRequest, admin, note: str) -> None:
    """Retrait d'une demande abusive par l'administration (annulation journalisée et notifiée)."""
    if request.status in {Status.COMPLETED, Status.CANCELLED, Status.EXPIRED}:
        return
    cancel(request, admin, note or "Contenu retiré par la modération")
    request.moderation_note = note[:255]
    request.save(update_fields=["moderation_note", "updated_at"])
    log_event(request, Event.MODERATED, admin, note=note)
    record("service_request.moderated", target=request, actor=admin, note=note)
    notifications.notify(
        request.client,
        NotificationType.REQUEST_STATUS,
        "Demande retirée",
        "Votre demande a été retirée par la modération.",
        request_url(request, for_client=True),
        {"request": str(request.pk)},
    )


# --------------------------------------------------------------------------
# Tâches planifiées (commande run_scheduled_tasks)
# --------------------------------------------------------------------------
def expire_overdue(now=None) -> int:
    now = now or timezone.now()
    count = 0
    for request in ServiceRequest.objects.filter(status=Status.PUBLISHED, expires_at__lt=now):
        with transaction.atomic():
            request.status = Status.EXPIRED
            request.save(update_fields=["status", "updated_at"])
            closed = close_pending_proposals(request, "Demande expirée")
            log_event(request, Event.EXPIRED, from_status=Status.PUBLISHED, to_status=Status.EXPIRED)
        notifications.notify(
            request.client,
            NotificationType.REQUEST_STATUS,
            "Demande expirée",
            f"Votre demande « {request.title} » a expiré. Vous pouvez en publier une nouvelle.",
            request_url(request, for_client=True),
            {"request": str(request.pk)},
        )
        for proposal in closed:
            notifications.notify(
                proposal.professional.user,
                NotificationType.REQUEST_STATUS,
                "Demande expirée",
                f"La demande « {request.title} » a expiré.",
                request_url(request, for_client=False),
                {"request": str(request.pk)},
            )
        count += 1
    return count


def send_reminders(now=None) -> dict[str, int]:
    """Rappels : demande bientôt expirée sans prestataire ; prestation terminée non évaluée."""
    now = now or timezone.now()
    horizon = now + timedelta(days=settings.REQUEST_REMINDER_DAYS)
    expiring = ServiceRequest.objects.filter(
        status=Status.PUBLISHED, expires_at__gt=now, expires_at__lte=horizon, reminder_sent_at__isnull=True
    )
    unreviewed = ServiceRequest.objects.filter(
        status=Status.COMPLETED,
        review__isnull=True,
        review_reminder_sent_at__isnull=True,
        completed_at__lte=now - timedelta(days=settings.REQUEST_REMINDER_DAYS),
        completed_at__gte=now - timedelta(days=settings.REVIEW_WINDOW_DAYS),
    )
    counts = {"expiring": 0, "unreviewed": 0}
    for request in expiring:
        notifications.notify(
            request.client,
            NotificationType.REMINDER,
            "Votre demande expire bientôt",
            f"« {request.title} » expire le {timezone.localtime(request.expires_at):%d/%m/%Y}. "
            "Choisissez une proposition ou republiez-la.",
            request_url(request, for_client=True),
            {"request": str(request.pk)},
        )
        ServiceRequest.objects.filter(pk=request.pk).update(reminder_sent_at=now)
        counts["expiring"] += 1
    for request in unreviewed:
        notifications.notify(
            request.client,
            NotificationType.REMINDER,
            "Évaluez votre prestation",
            f"Que pensez-vous du travail réalisé pour « {request.title} » ?",
            request_url(request, for_client=True),
            {"request": str(request.pk)},
        )
        ServiceRequest.objects.filter(pk=request.pk).update(review_reminder_sent_at=now)
        counts["unreviewed"] += 1
    return counts


# --------------------------------------------------------------------------
# Pièces jointes
# --------------------------------------------------------------------------
def add_attachment(request: ServiceRequest, upload) -> ServiceRequestAttachment:
    if request.status not in EDITABLE_STATUSES:
        raise InvalidTransition("Les pièces jointes ne peuvent plus être modifiées.")
    if request.attachments.count() >= settings.REQUEST_MAX_ATTACHMENTS:
        raise ValidationError({"file": [f"Maximum {settings.REQUEST_MAX_ATTACHMENTS} pièces jointes par demande."]})
    stored = files.prepare_attachment(upload)
    attachment = ServiceRequestAttachment(
        request=request,
        kind=stored.kind,
        original_name=stored.original_name,
        content_type=stored.content_type,
        size_bytes=stored.size,
    )
    attachment.file.save(files.random_name(stored.extension), stored.content, save=False)
    attachment.save()
    return attachment


def delete_attachment(attachment: ServiceRequestAttachment) -> None:
    if attachment.request.status not in EDITABLE_STATUSES:
        raise InvalidTransition("Les pièces jointes ne peuvent plus être modifiées.")
    files.delete_file(attachment.file)
    attachment.delete()
