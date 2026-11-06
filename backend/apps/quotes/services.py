"""
Règles métier des propositions.

L'acceptation s'exécute dans UNE transaction avec verrouillage de la demande et de la
proposition : deux acceptations simultanées ne peuvent pas aboutir (la seconde échoue sur
l'état de la demande, et la base refuse de toute façon deux propositions acceptées).
"""

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.accounts.exceptions import Conflict
from apps.accounts.roles import RoleCode
from apps.core import files
from apps.notifications import services as notifications
from apps.notifications.models import NotificationType
from apps.profiles import services as profile_services
from apps.services import services as request_services
from apps.services.exceptions import InvalidTransition
from apps.services.models import ServiceRequest

from .models import Proposal

Status = Proposal.Status
RequestStatus = ServiceRequest.Status


def proposer_profile(user):
    """Profil du professionnel autorisé à répondre : rôle actif, téléphone vérifié, profil publié."""
    if not user.has_role(RoleCode.PROFESSIONAL):
        raise PermissionDenied(
            "Le rôle « Professionnel » est nécessaire pour répondre à une demande.", code="role_required"
        )
    profile = getattr(user, "professional_profile", None)
    if profile is None or not profile_services.is_publicly_visible(profile):
        raise PermissionDenied(
            "Publiez d'abord votre profil professionnel pour répondre aux demandes.", code="profile_not_published"
        )
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    return profile


def _own_url(request) -> str:
    return f"/mes-demandes/{request.pk}"


def _pro_url(request) -> str:
    return f"/demandes/{request.pk}"


def create_proposal(user, request_id, data: dict) -> Proposal:
    profile = proposer_profile(user)
    with transaction.atomic():
        request = get_object_or_404(ServiceRequest.objects.select_for_update(of=("self",)), pk=request_id)
        if request.client_id == user.pk:
            raise PermissionDenied("Vous ne pouvez pas répondre à votre propre demande.", code="own_request")
        if request.status != RequestStatus.PUBLISHED or (request.expires_at and request.expires_at <= timezone.now()):
            raise InvalidTransition("Cette demande n'accepte plus de propositions.")
        previous = Proposal.objects.filter(request=request, professional=profile).order_by("-created_at")
        if previous.filter(status__in=[Status.PENDING, Status.ACCEPTED]).exists():
            raise Conflict("Vous avez déjà une proposition active pour cette demande.", code="proposal_exists")
        if previous.filter(status=Status.REJECTED).exists():
            raise Conflict("Le client a déjà refusé votre proposition pour cette demande.", code="proposal_rejected")
        try:
            proposal = Proposal.objects.create(request=request, professional=profile, **data)
        except IntegrityError as exc:  # course entre deux envois simultanés
            raise Conflict("Vous avez déjà une proposition active pour cette demande.", code="proposal_exists") from exc
    notifications.notify(
        request.client,
        NotificationType.PROPOSAL_RECEIVED,
        "Nouvelle proposition reçue",
        f"{profile.public_name} propose {proposal.amount:,} FCFA pour « {request.title} ».".replace(",", " "),
        _own_url(request),
        {"request": str(request.pk), "proposal": str(proposal.pk)},
    )
    return proposal


def update_proposal(proposal: Proposal, user, data: dict) -> Proposal:
    if proposal.status != Status.PENDING or proposal.request.status != RequestStatus.PUBLISHED:
        raise InvalidTransition("Cette proposition ne peut plus être modifiée.")
    for name, value in data.items():
        setattr(proposal, name, value)
    proposal.save()
    notifications.notify(
        proposal.request.client,
        NotificationType.PROPOSAL_RECEIVED,
        "Proposition modifiée",
        f"{proposal.professional.public_name} a modifié sa proposition pour « {proposal.request.title} ».",
        _own_url(proposal.request),
        {"request": str(proposal.request_id), "proposal": str(proposal.pk)},
    )
    return proposal


def withdraw(proposal: Proposal, user) -> Proposal:
    if proposal.status != Status.PENDING:
        raise InvalidTransition("Seule une proposition en attente peut être retirée.")
    proposal.status = Status.WITHDRAWN
    proposal.decided_at = timezone.now()
    proposal.save(update_fields=["status", "decided_at", "updated_at"])
    notifications.notify(
        proposal.request.client,
        NotificationType.REQUEST_STATUS,
        "Proposition retirée",
        f"{proposal.professional.public_name} a retiré sa proposition pour « {proposal.request.title} ».",
        _own_url(proposal.request),
        {"request": str(proposal.request_id)},
    )
    return proposal


def reject(proposal_id, client, note: str = "") -> Proposal:
    with transaction.atomic():
        proposal = (
            Proposal.objects.select_for_update(of=("self",))
            .select_related("request", "professional__user")
            .get(pk=proposal_id)
        )
        if proposal.request.client_id != client.pk:
            raise PermissionDenied("Seul le client peut refuser une proposition.")
        if proposal.status != Status.PENDING:
            raise InvalidTransition("Seule une proposition en attente peut être refusée.")
        proposal.status = Status.REJECTED
        proposal.decided_at = timezone.now()
        proposal.decision_note = note[:255]
        proposal.save(update_fields=["status", "decided_at", "decision_note", "updated_at"])
    notifications.notify(
        proposal.professional.user,
        NotificationType.PROPOSAL_REJECTED,
        "Proposition refusée",
        f"Votre proposition pour « {proposal.request.title} » n'a pas été retenue.",
        _pro_url(proposal.request),
        {"request": str(proposal.request_id), "proposal": str(proposal.pk)},
    )
    return proposal


def accept(proposal_id, client) -> Proposal:
    """Accepte une proposition : une seule par demande ; les autres propositions actives sont clôturées."""
    expired = False
    with transaction.atomic():
        request = ServiceRequest.objects.select_for_update(of=("self",)).get(
            pk=Proposal.objects.values_list("request_id", flat=True).get(pk=proposal_id)
        )
        proposal = (
            Proposal.objects.select_for_update(of=("self",)).select_related("professional__user").get(pk=proposal_id)
        )
        if request.client_id != client.pk:
            raise PermissionDenied("Seul le client peut accepter une proposition.")
        if request.status != RequestStatus.PUBLISHED:
            raise InvalidTransition("Un prestataire a déjà été sélectionné ou la demande n'est plus ouverte.")
        if proposal.status != Status.PENDING:
            raise InvalidTransition("Seule une proposition en attente peut être acceptée.")
        if proposal.valid_until and proposal.valid_until < timezone.localdate():
            proposal.status = Status.EXPIRED
            proposal.decided_at = timezone.now()
            proposal.save(update_fields=["status", "decided_at", "updated_at"])
            expired = True  # l'expiration est enregistrée ; l'erreur est levée après la validation de la transaction
        else:
            proposal.status = Status.ACCEPTED
            proposal.decided_at = timezone.now()
            proposal.save(update_fields=["status", "decided_at", "updated_at"])
            others = list(
                Proposal.objects.filter(request=request, status=Status.PENDING)
                .exclude(pk=proposal.pk)
                .select_related("professional__user")
            )
            Proposal.objects.filter(pk__in=[o.pk for o in others]).update(
                status=Status.REJECTED, decided_at=timezone.now(), decision_note="Une autre proposition a été retenue."
            )
            request_services.select_provider(request, proposal.professional, proposal.amount, client)
    if expired:
        raise InvalidTransition("Cette proposition a expiré.")

    notifications.notify(
        proposal.professional.user,
        NotificationType.PROPOSAL_ACCEPTED,
        "Votre proposition est acceptée",
        f"{request.client.first_name or 'Le client'} a retenu votre proposition pour « {request.title} ».",
        _pro_url(request),
        {"request": str(request.pk), "proposal": str(proposal.pk)},
    )
    for other in others:
        notifications.notify(
            other.professional.user,
            NotificationType.PROPOSAL_REJECTED,
            "Proposition non retenue",
            f"Le client a choisi un autre prestataire pour « {request.title} ».",
            _pro_url(request),
            {"request": str(request.pk), "proposal": str(other.pk)},
        )
    return proposal


def expire_proposals(today=None) -> int:
    """Expire les propositions dont la date de validité est dépassée (commande planifiée)."""
    today = today or timezone.localdate()
    count = 0
    for proposal in Proposal.objects.filter(status=Status.PENDING, valid_until__lt=today).select_related(
        "professional__user", "request"
    ):
        proposal.status = Status.EXPIRED
        proposal.decided_at = timezone.now()
        proposal.decision_note = "Date de validité dépassée"
        proposal.save(update_fields=["status", "decided_at", "decision_note", "updated_at"])
        notifications.notify(
            proposal.professional.user,
            NotificationType.REQUEST_STATUS,
            "Proposition expirée",
            f"Votre proposition pour « {proposal.request.title} » a expiré.",
            _pro_url(proposal.request),
            {"request": str(proposal.request_id)},
        )
        count += 1
    return count


def set_attachment(proposal: Proposal, upload) -> Proposal:
    if proposal.status != Status.PENDING:
        raise InvalidTransition("La pièce jointe ne peut plus être modifiée.")
    stored = files.prepare_attachment(upload)
    old = proposal.attachment.name if proposal.attachment else None
    proposal.attachment.save(files.random_name(stored.extension), stored.content, save=False)
    proposal.attachment_name = stored.original_name
    proposal.save(update_fields=["attachment", "attachment_name", "updated_at"])
    if old:
        proposal.attachment.storage.delete(old)
    return proposal


def remove_attachment(proposal: Proposal) -> Proposal:
    if proposal.status != Status.PENDING:
        raise InvalidTransition("La pièce jointe ne peut plus être modifiée.")
    files.delete_file(proposal.attachment)
    proposal.attachment = ""
    proposal.attachment_name = ""
    proposal.save(update_fields=["attachment", "attachment_name", "updated_at"])
    return proposal
