"""Règles métier du module Emploi et missions, toutes vérifiées côté serveur."""

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.roles import RoleCode
from apps.administration.platform import job_requires_approval
from apps.administration.services import record
from apps.core import files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_many
from apps.organizations.models import OrganizationProfile
from apps.profiles.services import unique_slug
from apps.services.exceptions import InvalidTransition

from .models import Interview, JobApplication, Opportunity

Status = Opportunity.Status
Type = Opportunity.OpportunityType
AppStatus = JobApplication.Status
IEStatus = Interview.Status

EDITABLE = (Status.DRAFT, Status.PENDING_REVIEW, Status.PUBLISHED, Status.SUSPENDED)
LIVE_APPLICATION = (AppStatus.SENT, AppStatus.UNDER_REVIEW, AppStatus.SHORTLISTED, AppStatus.INTERVIEW_PROPOSED)
WITHDRAWABLE = LIVE_APPLICATION
REVIEWABLE_OFFER = (Status.PUBLISHED, Status.SUSPENDED, Status.FILLED, Status.EXPIRED)
TRANSITIONS = {
    AppStatus.SENT: {"review", "shortlist", "accept", "reject"},  # une mission peut être confiée directement
    AppStatus.UNDER_REVIEW: {"shortlist", "accept", "reject"},
    AppStatus.SHORTLISTED: {"accept", "reject"},
    AppStatus.INTERVIEW_PROPOSED: {"accept", "reject"},
    AppStatus.ACCEPTED: {"reject"},
}
RESULT = {
    "review": AppStatus.UNDER_REVIEW,
    "shortlist": AppStatus.SHORTLISTED,
    "accept": AppStatus.ACCEPTED,
    "reject": AppStatus.REJECTED,
}
STATUS_TEXT = {
    "review": ("Candidature en cours d'examen", "Votre candidature pour « {t} » est en cours d'examen."),
    "shortlist": ("Candidature présélectionnée", "Vous êtes présélectionné(e) pour « {t} »."),
    "accept": ("Candidature acceptée", "Félicitations : votre candidature pour « {t} » est acceptée."),
    "reject": ("Candidature refusée", "Votre candidature pour « {t} » n'a pas été retenue."),
}


# --------------------------------------------------------------------------
# Droits
# --------------------------------------------------------------------------
def can_manage(user, opportunity: Opportunity) -> bool:
    if not user.is_authenticated:
        return False
    return opportunity.owner_id == user.pk or (
        opportunity.organization_id is not None and opportunity.organization.owner_id == user.pk
    )


def require_manage(user, opportunity: Opportunity) -> None:
    if not can_manage(user, opportunity):
        raise NotFound("Offre introuvable.")  # on ne révèle pas l'existence de l'offre d'un autre


def recruiters_of(opportunity: Opportunity) -> set:
    people = {opportunity.owner}
    if opportunity.organization_id:
        people.add(opportunity.organization.owner)
    return people


def person_label(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.display_name or "Un candidat"


def poster_name(opportunity: Opportunity) -> str:
    if opportunity.organization_id:
        return opportunity.organization.organization_name
    owner = opportunity.owner
    first = owner.first_name or owner.display_name or "Particulier"
    return f"{first} {owner.last_name[0]}." if owner.last_name else first


# --------------------------------------------------------------------------
# Offres et missions
# --------------------------------------------------------------------------
def create_opportunity(user, data: dict, *, as_organization: bool = False) -> Opportunity:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    opportunity_type = data["opportunity_type"]
    if opportunity_type not in Opportunity.MISSION_TYPES and not user.has_role(RoleCode.RECRUITER):
        raise PermissionDenied(
            "Publier une offre d'emploi, de stage ou d'apprentissage nécessite le rôle Entreprise / recruteur "
            "(validé par l'administration). Les missions ponctuelles sont ouvertes à tous.",
            code="role_required",
        )
    organization = None
    if as_organization:
        organization = OrganizationProfile.objects.filter(owner=user, is_active=True).first()
        if organization is None:
            raise ValidationError({"organization": ["Créez d'abord le profil de votre organisation."]})
    skills = data.pop("skills", [])
    opportunity = Opportunity.objects.create(
        owner=user, organization=organization, slug=unique_slug(data["title"], model=Opportunity), **data
    )
    opportunity.skills.set(skills)
    return opportunity


def update_opportunity(opportunity: Opportunity, user, data: dict) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status not in EDITABLE:
        raise InvalidTransition("Cette offre n'est plus modifiable.")
    skills = data.pop("skills", None)
    if "opportunity_type" in data and data["opportunity_type"] != opportunity.opportunity_type:
        if opportunity.applications.exists():
            raise InvalidTransition("Le type ne peut plus changer : des candidatures ont déjà été reçues.")
        if (data["opportunity_type"] in Opportunity.MISSION_TYPES) != (opportunity.kind == Opportunity.Kind.MISSION):
            raise ValidationError(
                {"opportunity_type": ["Une offre d'emploi ne peut pas devenir une mission (et inversement)."]}
            )
    if "positions" in data and data["positions"] < accepted_count(opportunity):
        raise ValidationError(
            {"positions": ["Des candidats sont déjà acceptés : le nombre de postes ne peut pas être inférieur."]}
        )
    for field, value in data.items():
        setattr(opportunity, field, value)
    opportunity.save()
    if skills is not None:
        opportunity.skills.set(skills)
    return opportunity


def accepted_count(opportunity: Opportunity) -> int:
    return opportunity.applications.filter(status=AppStatus.ACCEPTED).count()


def publication_errors(opportunity: Opportunity) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}

    def need(field, message, condition):
        if not condition:
            errors.setdefault(field, []).append(message)

    today = timezone.localdate()
    need("description", "Décrivez l'offre (50 caractères minimum).", len(opportunity.description.strip()) >= 50)
    need("positions", "Indiquez le nombre de postes (au moins 1).", opportunity.positions >= 1)
    need(
        "compensation_period",
        "Indiquez la rémunération ou le budget (ou « à discuter »).",
        opportunity.compensation_period == Opportunity.Period.TO_DISCUSS
        or opportunity.compensation_min is not None
        or opportunity.compensation_max is not None,
    )
    if opportunity.work_mode != Opportunity.WorkMode.REMOTE:
        need(
            "location",
            "Indiquez le lieu (localité).",
            bool(opportunity.location_id or opportunity.locality_details.strip()),
        )
    if opportunity.kind == Opportunity.Kind.MISSION or opportunity.opportunity_type == Type.FIXED_TERM:
        need("start_date", "Indiquez la date de début.", bool(opportunity.start_date))
    if opportunity.opportunity_type in (Type.FIXED_TERM, *Opportunity.TRAINEE_TYPES):
        need(
            "end_date",
            "Indiquez la date de fin (durée de la mission, du contrat, du stage ou de l'apprentissage).",
            bool(opportunity.end_date),
        )
    if opportunity.start_date and opportunity.end_date:
        need("end_date", "La date de fin doit suivre la date de début.", opportunity.end_date >= opportunity.start_date)
    if opportunity.application_deadline:
        need(
            "application_deadline",
            "La date limite de candidature ne peut pas être dans le passé.",
            opportunity.application_deadline >= today,
        )
        if opportunity.start_date:
            need(
                "application_deadline",
                "La date limite doit précéder le début.",
                opportunity.application_deadline <= opportunity.start_date,
            )
    elif opportunity.start_date:
        need("start_date", "La date de début ne peut pas être dans le passé.", opportunity.start_date >= today)
    return errors


def publish(opportunity: Opportunity, user) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status != Status.DRAFT:
        raise InvalidTransition("Seul un brouillon peut être publié.")
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    errors = publication_errors(opportunity)
    if errors:
        raise ValidationError(errors, code="opportunity_incomplete")
    if job_requires_approval():
        opportunity.status = Status.PENDING_REVIEW
        opportunity.save(update_fields=["status", "updated_at"])
        return opportunity
    return _go_public(opportunity)


def _go_public(opportunity: Opportunity) -> Opportunity:
    opportunity.status, opportunity.status_note = Status.PUBLISHED, ""
    opportunity.published_at = opportunity.published_at or timezone.now()
    opportunity.suspended_by_admin = False
    opportunity.save(update_fields=["status", "status_note", "published_at", "suspended_by_admin", "updated_at"])
    return opportunity


def approve(opportunity: Opportunity, admin) -> Opportunity:
    if opportunity.status != Status.PENDING_REVIEW:
        raise InvalidTransition("Cette offre n'est pas en attente de validation.")
    _go_public(opportunity)
    record("job.approved", target=opportunity, actor=admin)
    notify(
        opportunity.owner,
        NotificationType.JOB_STATUS,
        "Offre validée",
        f"« {opportunity.title} » est publiée.",
        f"/espace-recruteur/offres/{opportunity.pk}",
    )
    return opportunity


def reject_review(opportunity: Opportunity, admin, note: str) -> Opportunity:
    if opportunity.status != Status.PENDING_REVIEW:
        raise InvalidTransition("Cette offre n'est pas en attente de validation.")
    opportunity.status, opportunity.status_note = Status.DRAFT, note[:255]
    opportunity.save(update_fields=["status", "status_note", "updated_at"])
    record("job.review_rejected", target=opportunity, actor=admin, note=note)
    notify(
        opportunity.owner,
        NotificationType.JOB_STATUS,
        "Offre à corriger",
        note or f"« {opportunity.title} » n'a pas été validée.",
        f"/espace-recruteur/offres/{opportunity.pk}",
    )
    return opportunity


def suspend(opportunity: Opportunity, user) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status not in (Status.PUBLISHED, Status.PENDING_REVIEW):
        raise InvalidTransition("Seule une offre publiée peut être suspendue.")
    opportunity.status = Status.SUSPENDED
    opportunity.save(update_fields=["status", "updated_at"])
    return opportunity


def resume(opportunity: Opportunity, user) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status != Status.SUSPENDED:
        raise InvalidTransition("Seule une offre suspendue peut être remise en ligne.")
    if opportunity.suspended_by_admin:
        raise PermissionDenied(
            "Cette offre a été suspendue par l'administration : contactez-la.", code="suspended_by_admin"
        )
    deadline = opportunity.application_deadline
    if deadline and deadline < timezone.localdate():
        opportunity.status = Status.EXPIRED
        opportunity.save(update_fields=["status", "updated_at"])
        raise InvalidTransition("La date limite de candidature est dépassée : modifiez-la avant de republier.")
    opportunity.status = Status.PUBLISHED
    opportunity.save(update_fields=["status", "updated_at"])
    return opportunity


def admin_suspend(opportunity: Opportunity, admin, note: str = "") -> Opportunity:
    if opportunity.status not in (Status.PUBLISHED, Status.PENDING_REVIEW, Status.SUSPENDED):
        raise InvalidTransition("Cette offre ne peut pas être suspendue par la modération dans cet état.")
    opportunity.status, opportunity.suspended_by_admin = Status.SUSPENDED, True
    opportunity.status_note = (note or "Suspendue par l'administration.")[:255]
    opportunity.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("job.suspended_by_admin", target=opportunity, actor=admin, note=note)
    notify(
        opportunity.owner,
        NotificationType.JOB_STATUS,
        "Offre suspendue",
        opportunity.status_note,
        f"/espace-recruteur/offres/{opportunity.pk}",
    )
    return opportunity


def admin_restore(opportunity: Opportunity, admin) -> Opportunity:
    if opportunity.status != Status.SUSPENDED:
        raise InvalidTransition("Cette offre n'est pas suspendue.")
    _go_public(opportunity)
    record("job.restored_by_admin", target=opportunity, actor=admin)
    return opportunity


def mark_filled(opportunity: Opportunity, user) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status not in (Status.PUBLISHED, Status.SUSPENDED):
        raise InvalidTransition("Seule une offre en ligne peut être marquée comme pourvue.")
    opportunity.status = Status.FILLED
    opportunity.save(update_fields=["status", "updated_at"])
    return opportunity


def cancel(opportunity: Opportunity, user, reason: str = "") -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status not in (Status.PENDING_REVIEW, Status.PUBLISHED, Status.SUSPENDED):
        raise InvalidTransition("Cette offre ne peut pas être clôturée dans cet état.")
    opportunity.status, opportunity.status_note = Status.CANCELLED, reason[:255]
    opportunity.save(update_fields=["status", "status_note", "updated_at"])
    _notify_applicants(
        opportunity,
        "Offre clôturée",
        f"« {opportunity.title} » est clôturée par le recruteur." + (f" Motif : {reason}" if reason else ""),
        LIVE_APPLICATION,
    )
    record("job.cancelled", target=opportunity, actor=user, reason=reason)
    return opportunity


def archive(opportunity: Opportunity, user) -> Opportunity:
    require_manage(user, opportunity)
    if opportunity.status not in (Status.DRAFT, Status.FILLED, Status.EXPIRED, Status.CANCELLED):
        raise InvalidTransition("Seule une offre en brouillon, pourvue, expirée ou annulée peut être archivée.")
    opportunity.status = Status.ARCHIVED
    opportunity.save(update_fields=["status", "updated_at"])
    return opportunity


def delete_opportunity(opportunity: Opportunity, user) -> None:
    require_manage(user, opportunity)
    if opportunity.status != Status.DRAFT or opportunity.applications.exists():
        raise InvalidTransition("Seul un brouillon sans candidature peut être supprimé ; sinon archivez ou clôturez.")
    opportunity.delete()


def expire_overdue() -> int:
    """Passe en « Expirée » les offres publiées dont la date limite est dépassée (tâche planifiée)."""
    today = timezone.localdate()
    count = 0
    for opportunity in Opportunity.objects.filter(
        status=Status.PUBLISHED, application_deadline__lt=today
    ).select_related("owner"):
        opportunity.status = Status.EXPIRED
        opportunity.save(update_fields=["status", "updated_at"])
        notify(
            opportunity.owner,
            NotificationType.JOB_STATUS,
            "Offre expirée",
            f"La date limite de « {opportunity.title} » est dépassée.",
            f"/espace-recruteur/offres/{opportunity.pk}",
        )
        count += 1
    return count


def _notify_applicants(opportunity, title, body, statuses) -> int:
    users = [a.applicant for a in opportunity.applications.filter(status__in=statuses).select_related("applicant")]
    return notify_many(
        users,
        NotificationType.JOB_STATUS,
        title,
        body,
        "/espace-candidat/candidatures",
        {"opportunity": str(opportunity.pk)},
    )


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
def apply(user, opportunity: Opportunity, data: dict, cv_upload=None) -> JobApplication:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    if can_manage(user, opportunity):
        raise PermissionDenied("Vous ne pouvez pas postuler à votre propre offre.", code="own_offer")
    if opportunity.status != Status.PUBLISHED:
        raise InvalidTransition("Cette offre n'accepte plus de candidatures.", code="applications_closed")
    if opportunity.application_deadline and timezone.localdate() > opportunity.application_deadline:
        raise InvalidTransition("La date limite de candidature est dépassée.", code="applications_closed")
    stored = files.prepare_attachment(cv_upload) if cv_upload is not None else None
    try:
        with transaction.atomic():
            existing = (
                JobApplication.objects.select_for_update().filter(opportunity=opportunity, applicant=user).first()
            )
            if existing is None:
                application = JobApplication(opportunity=opportunity, applicant=user, **data)
            elif existing.status == AppStatus.WITHDRAWN:
                application = existing
                for field, value in data.items():
                    setattr(application, field, value)
                application.status, application.decision_message, application.decided_at = AppStatus.SENT, "", None
            else:
                raise Conflict("Vous avez déjà postulé à cette offre.", code="application_exists")
            if stored is not None:
                if application.cv_file:
                    files.delete_file(application.cv_file)
                application.cv_name, application.cv_content_type = stored.original_name, stored.content_type
                application.cv_file.save(files.random_name(stored.extension), stored.content, save=False)
            application.save()
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà postulé à cette offre.", code="application_exists") from exc
    notify_many(
        recruiters_of(opportunity),
        NotificationType.JOB_APPLICATION,
        "Nouvelle candidature",
        f"{person_label(user)} a postulé à « {opportunity.title} ».",
        f"/espace-recruteur/offres/{opportunity.pk}/candidatures",
        {"opportunity": str(opportunity.pk)},
    )
    return application


def withdraw(application: JobApplication, user) -> JobApplication:
    if application.applicant_id != user.pk:
        raise NotFound("Candidature introuvable.")
    if application.status not in WITHDRAWABLE:
        raise InvalidTransition("Cette candidature ne peut plus être retirée.")
    application.status = AppStatus.WITHDRAWN
    application.save(update_fields=["status", "updated_at"])
    application.interviews.exclude(status__in=(IEStatus.CANCELLED, IEStatus.DECLINED)).update(status=IEStatus.CANCELLED)
    opportunity = application.opportunity
    notify_many(
        recruiters_of(opportunity),
        NotificationType.JOB_APPLICATION,
        "Candidature retirée",
        f"{person_label(user)} a retiré sa candidature à « {opportunity.title} ».",
        f"/espace-recruteur/offres/{opportunity.pk}/candidatures",
    )
    return application


def decide(application: JobApplication, user, decision: str, message: str = "") -> JobApplication:
    with transaction.atomic():
        opportunity = Opportunity.objects.select_for_update().get(pk=application.opportunity_id)
        require_manage(user, opportunity)
        application = JobApplication.objects.select_for_update().select_related("applicant").get(pk=application.pk)
        if opportunity.status not in REVIEWABLE_OFFER:
            raise InvalidTransition("Les candidatures de cette offre ne peuvent plus être traitées.")
        if decision not in TRANSITIONS.get(application.status, set()):
            raise InvalidTransition("Cette décision n'est pas possible pour l'état actuel de la candidature.")
        if decision == "accept" and accepted_count(opportunity) >= opportunity.positions:
            raise Conflict(
                "Tous les postes sont pourvus : refusez ou ajustez le nombre de postes.", code="positions_filled"
            )
        application.status = RESULT[decision]
        application.decision_message = message[:500]
        application.decided_at, application.decided_by = timezone.now(), user
        application.save(update_fields=["status", "decision_message", "decided_at", "decided_by", "updated_at"])
        if decision in ("accept", "reject"):
            application.interviews.filter(status__in=(IEStatus.PROPOSED, IEStatus.CHANGE_REQUESTED)).update(
                status=IEStatus.CANCELLED
            )
        if (
            decision == "accept"
            and opportunity.status == Status.PUBLISHED
            and accepted_count(opportunity) >= opportunity.positions
        ):
            opportunity.status = Status.FILLED
            opportunity.save(update_fields=["status", "updated_at"])
    title, body = STATUS_TEXT[decision]
    notify(
        application.applicant,
        NotificationType.JOB_STATUS,
        title,
        body.format(t=opportunity.title) + (f" Message : {message}" if message else ""),
        "/espace-candidat/candidatures",
        {"application": str(application.pk)},
    )
    record("job.application_decided", target=application, actor=user, decision=decision)
    return application


def set_note(application: JobApplication, user, note: str) -> JobApplication:
    require_manage(user, application.opportunity)
    application.recruiter_note = note
    application.save(update_fields=["recruiter_note", "updated_at"])
    return application


# --------------------------------------------------------------------------
# Entretiens
# --------------------------------------------------------------------------
def propose_interview(application: JobApplication, user, data: dict) -> Interview:
    require_manage(user, application.opportunity)
    if application.status not in LIVE_APPLICATION:
        raise InvalidTransition("Un entretien ne peut être proposé que pour une candidature en cours.")
    if data["scheduled_at"] <= timezone.now():
        raise ValidationError({"scheduled_at": ["La date de l'entretien doit être dans le futur."]})
    if data["mode"] != Interview.Mode.PHONE and not data.get("location_or_link", "").strip():
        raise ValidationError({"location_or_link": ["Indiquez le lieu ou le lien de la rencontre."]})
    with transaction.atomic():
        # Une nouvelle proposition remplace les propositions encore ouvertes.
        application.interviews.filter(status__in=(IEStatus.PROPOSED, IEStatus.CHANGE_REQUESTED)).update(
            status=IEStatus.CANCELLED
        )
        interview = Interview.objects.create(application=application, created_by=user, **data)
        application.status = AppStatus.INTERVIEW_PROPOSED
        application.save(update_fields=["status", "updated_at"])
    notify(
        application.applicant,
        NotificationType.JOB_INTERVIEW,
        "Entretien proposé",
        f"Entretien pour « {application.opportunity.title} » le {interview.scheduled_at:%d/%m/%Y à %H:%M}.",
        "/espace-candidat/entretiens",
        {"interview": str(interview.pk)},
    )
    return interview


def respond_interview(interview: Interview, user, action: str, message: str = "") -> Interview:
    application = interview.application
    if application.applicant_id != user.pk:
        raise NotFound("Entretien introuvable.")
    if interview.status != IEStatus.PROPOSED:
        raise InvalidTransition("Cet entretien n'attend plus de réponse.")
    if application.status != AppStatus.INTERVIEW_PROPOSED:
        raise InvalidTransition("La candidature n'est plus en phase d'entretien.")
    if action == "change" and not message.strip():
        raise ValidationError({"message": ["Précisez la modification souhaitée (date, heure, lieu…)."]})
    interview.status = {"accept": IEStatus.ACCEPTED, "decline": IEStatus.DECLINED, "change": IEStatus.CHANGE_REQUESTED}[
        action
    ]
    interview.candidate_message = message[:500]
    interview.save(update_fields=["status", "candidate_message", "updated_at"])
    verb = {"accept": "accepté", "decline": "refusé", "change": "demandé une modification de"}[action]
    notify_many(
        recruiters_of(application.opportunity),
        NotificationType.JOB_INTERVIEW,
        "Réponse à un entretien",
        f"{person_label(user)} a {verb} l'entretien du {interview.scheduled_at:%d/%m/%Y à %H:%M}.",
        f"/espace-recruteur/offres/{application.opportunity_id}/candidatures",
    )
    return interview


def cancel_interview(interview: Interview, user) -> Interview:
    application = interview.application
    require_manage(user, application.opportunity)
    if interview.status in (IEStatus.CANCELLED, IEStatus.DECLINED):
        raise InvalidTransition("Cet entretien est déjà clos.")
    interview.status = IEStatus.CANCELLED
    interview.save(update_fields=["status", "updated_at"])
    if (
        application.status == AppStatus.INTERVIEW_PROPOSED
        and not application.interviews.exclude(pk=interview.pk)
        .filter(status__in=(IEStatus.PROPOSED, IEStatus.ACCEPTED, IEStatus.CHANGE_REQUESTED))
        .exists()
    ):
        application.status = AppStatus.SHORTLISTED
        application.save(update_fields=["status", "updated_at"])
    notify(
        application.applicant,
        NotificationType.JOB_INTERVIEW,
        "Entretien annulé",
        f"L'entretien du {interview.scheduled_at:%d/%m/%Y à %H:%M} "
        f"pour « {application.opportunity.title} » est annulé.",
        "/espace-candidat/entretiens",
    )
    return interview
