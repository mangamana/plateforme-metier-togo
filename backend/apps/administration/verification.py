"""
Vérification des professionnels, qualifications et organisations.

Principes :
- téléverser un document ne « vérifie » rien : seul un administrateur peut valider un dossier, et sa décision est
  journalisée avec un historique complet ;
- les documents (pièces d'identité, justificatifs) sont privés : téléchargeables uniquement par leur propriétaire
  et par les administrateurs de la plateforme, jamais exposés publiquement ;
- une organisation n'est présentée comme vérifiée qu'après validation d'un dossier ou décision motivée.
"""

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.models import User
from apps.core import files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_many
from apps.organizations import services as organization_services
from apps.organizations.models import OrganizationProfile
from apps.profiles.models import ProfessionalQualification
from apps.services.exceptions import InvalidTransition

from .models import AuditLog, VerificationDocument, VerificationEvent, VerificationRequest
from .services import record

Kind = VerificationRequest.Kind
Status = VerificationRequest.Status
ACTIVE = (Status.PENDING, Status.IN_REVIEW, Status.INFO_REQUESTED, Status.VALIDATED)
OPEN = (Status.PENDING, Status.IN_REVIEW, Status.INFO_REQUESTED)
MAX_DOCUMENTS = 5

ADMIN_TRANSITIONS = {
    "start_review": ({Status.PENDING}, Status.IN_REVIEW),
    "request_info": ({Status.PENDING, Status.IN_REVIEW}, Status.INFO_REQUESTED),
    "validate": ({Status.PENDING, Status.IN_REVIEW}, Status.VALIDATED),
    "reject": ({Status.PENDING, Status.IN_REVIEW, Status.INFO_REQUESTED}, Status.REJECTED),
    "suspend": ({Status.VALIDATED}, Status.SUSPENDED),
}
NOTE_REQUIRED = {"request_info", "reject", "suspend"}
ACTION_EVENT = {
    "start_review": "REVIEW_STARTED",
    "request_info": "INFO_REQUESTED",
    "validate": "VALIDATED",
    "reject": "REJECTED",
    "suspend": "SUSPENDED",
}
NOTIFICATION = {
    "start_review": ("Dossier pris en charge", "Votre demande de vérification est en cours d'examen."),
    "request_info": (
        "Informations complémentaires demandées",
        "L'équipe a besoin d'informations pour examiner votre dossier.",
    ),
    "validate": ("Vérification validée", "Votre demande de vérification est validée."),
    "reject": ("Vérification refusée", "Votre demande de vérification n'a pas été retenue."),
    "suspend": ("Vérification suspendue", "Votre vérification a été suspendue."),
}


def platform_admins() -> list[User]:
    from django.db.models import Q

    return list(
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(user_roles__role__code="ADMIN", user_roles__status="ACTIVE"))
        .distinct()[:50]
    )


def _log(request: VerificationRequest, actor, action: str, note: str = "") -> None:
    VerificationEvent.objects.create(request=request, actor=actor, action=action, note=note[:500])


# --------------------------------------------------------------------------
# Côté demandeur
# --------------------------------------------------------------------------
def create_request(
    user, kind: str, message: str = "", organization_id=None, qualification_id=None
) -> VerificationRequest:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    organization = qualification = None
    target = kind
    if kind == Kind.ACTIVITY and getattr(user, "professional_profile", None) is None:
        raise ValidationError({"kind": ["Créez d'abord votre profil professionnel."]})
    if kind == Kind.ORGANIZATION:
        organization = OrganizationProfile.objects.filter(pk=organization_id, owner=user, is_active=True).first()
        if organization is None:
            raise NotFound("Organisation introuvable.")
        target = f"ORG:{organization.pk}"
    elif kind == Kind.QUALIFICATION:
        qualification = ProfessionalQualification.objects.filter(pk=qualification_id, profile__user=user).first()
        if qualification is None:
            raise NotFound("Qualification introuvable.")
        target = f"QUAL:{qualification.pk}"
    elif kind not in (Kind.IDENTITY, Kind.ACTIVITY):
        raise ValidationError({"kind": ["Type de vérification inconnu."]})
    try:
        with transaction.atomic():
            request = VerificationRequest.objects.create(
                applicant=user,
                kind=kind,
                target_key=target,
                organization=organization,
                qualification=qualification,
                message=message,
            )
            _log(request, user, "SUBMITTED")
    except IntegrityError as exc:
        raise Conflict(
            "Une demande est déjà en cours ou validée pour cet élément.", code="verification_exists"
        ) from exc
    if organization is not None:
        organization_services.set_verification_status(
            organization, OrganizationProfile.VerificationStatus.PENDING, user
        )
    notify_many(
        platform_admins(),
        NotificationType.VERIFICATION,
        "Nouveau dossier de vérification",
        f"{request.get_kind_display()} — {user.first_name} {user.last_name}".strip(),
        "/admin-dashboard/verifications",
    )
    return request


def get_own(user, pk) -> VerificationRequest:
    request = VerificationRequest.objects.filter(pk=pk, applicant=user).first()
    if request is None:
        raise NotFound("Dossier introuvable.")
    return request


def add_document(request: VerificationRequest, user, upload, label: str = "") -> VerificationDocument:
    if request.applicant_id != user.pk:
        raise NotFound("Dossier introuvable.")
    if request.status not in (Status.PENDING, Status.INFO_REQUESTED):
        raise InvalidTransition("Ce dossier ne peut plus recevoir de documents.")
    if request.documents.count() >= MAX_DOCUMENTS:
        raise ValidationError({"file": [f"Maximum {MAX_DOCUMENTS} documents par dossier."]})
    stored = files.prepare_attachment(upload)
    document = VerificationDocument(
        request=request,
        label=label[:80],
        original_name=stored.original_name,
        content_type=stored.content_type,
        size_bytes=stored.size,
    )
    document.file.save(files.random_name(stored.extension), stored.content, save=False)
    document.save()
    _log(request, user, "DOCUMENT_ADDED", stored.original_name)
    return document


def respond(request: VerificationRequest, user, message: str) -> VerificationRequest:
    if request.applicant_id != user.pk:
        raise NotFound("Dossier introuvable.")
    if request.status != Status.INFO_REQUESTED:
        raise InvalidTransition("Aucune information n'est attendue pour ce dossier.")
    request.status, request.message = Status.PENDING, (message or request.message)[:1000]
    request.save(update_fields=["status", "message", "updated_at"])
    _log(request, user, "INFO_PROVIDED", message)
    return request


def validated_badges(user) -> list[dict]:
    """Vérifications validées affichables publiquement (jamais les documents)."""
    kinds = VerificationRequest.objects.filter(
        applicant=user, status=Status.VALIDATED, kind__in=(Kind.IDENTITY, Kind.ACTIVITY)
    ).values_list("kind", flat=True)
    labels = {Kind.IDENTITY: "Identité vérifiée", Kind.ACTIVITY: "Activité professionnelle vérifiée"}
    return [{"kind": kind, "label": labels[kind]} for kind in kinds]


# --------------------------------------------------------------------------
# Côté administration
# --------------------------------------------------------------------------
def allowed_actions(request: VerificationRequest) -> list[str]:
    return [name for name, (sources, _target) in ADMIN_TRANSITIONS.items() if request.status in sources]


def admin_action(request_id, action: str, admin, note: str = "", ip: str | None = None) -> VerificationRequest:
    if action not in ADMIN_TRANSITIONS:
        raise ValidationError({"action": ["Action inconnue."]})
    if action in NOTE_REQUIRED and not note.strip():
        raise ValidationError({"note": ["Un motif est obligatoire pour cette décision."]})
    with transaction.atomic():
        request = (
            VerificationRequest.objects.select_for_update(of=("self",))
            .select_related("applicant", "organization", "qualification")
            .filter(pk=request_id)
            .first()
        )
        if request is None:
            raise NotFound("Dossier introuvable.")
        sources, target = ADMIN_TRANSITIONS[action]
        if request.status not in sources:
            raise InvalidTransition("Cette décision n'est pas possible dans l'état actuel du dossier.")
        if action == "validate" and not request.documents.exists():
            raise ValidationError({"note": ["Aucun justificatif joint : demandez des informations avant de valider."]})
        request.status, request.reviewer = target, admin
        if action == "request_info":
            request.requested_info = note[:1000]
        elif action in ("validate", "reject", "suspend"):
            request.decision_note = note[:500]
        request.save()
        _log(request, admin, ACTION_EVENT[action], note)
        _apply_effects(request, action, admin)
    record(f"verification.{action}", target=request, actor=admin, reason=note, kind=request.kind, ip=ip)
    title, body = NOTIFICATION[action]
    notify(
        request.applicant,
        NotificationType.VERIFICATION,
        title,
        body + (f" Motif : {note}" if note and action != "validate" else ""),
        "/mes-verifications",
        {"verification": str(request.pk)},
    )
    return request


def _apply_effects(request: VerificationRequest, action: str, admin) -> None:
    """Répercute la décision sur l'objet vérifié (organisation, qualification)."""
    verified = action == "validate"
    undone = action in ("reject", "suspend")
    if request.organization_id:
        status = (
            OrganizationProfile.VerificationStatus.VERIFIED
            if verified
            else OrganizationProfile.VerificationStatus.REJECTED
            if action == "reject"
            else OrganizationProfile.VerificationStatus.UNVERIFIED
            if action == "suspend"
            else OrganizationProfile.VerificationStatus.PENDING
        )
        organization_services.set_verification_status(request.organization, status, admin)
    if request.qualification_id and (verified or undone):
        qualification = request.qualification
        qualification.verification_status = (
            ProfessionalQualification.VerificationStatus.VERIFIED
            if verified
            else ProfessionalQualification.VerificationStatus.REJECTED
            if action == "reject"
            else ProfessionalQualification.VerificationStatus.DECLARED
        )
        qualification.verified_by, qualification.verified_at = (
            (admin if verified else None),
            (timezone.now() if verified else None),
        )
        qualification.verification_note = request.decision_note
        qualification.save(update_fields=["verification_status", "verified_by", "verified_at", "verification_note"])


__all__ = ["AuditLog"]
