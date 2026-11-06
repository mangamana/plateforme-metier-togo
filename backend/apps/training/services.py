"""
Règles métier du module Formation. Toutes les règles sont vérifiées ici, côté serveur : le frontend ne fait
que masquer ce qui n'est pas autorisé.
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.roles import RoleCode
from apps.administration.platform import training_requires_approval
from apps.administration.services import record
from apps.core import files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_many
from apps.organizations.models import OrganizationMember, OrganizationProfile
from apps.profiles.models import TrainerProfile
from apps.profiles.services import unique_slug
from apps.services.exceptions import InvalidTransition

from .models import (
    AcquiredSkill,
    ModuleProgress,
    Training,
    TrainingApplication,
    TrainingAttendance,
    TrainingCertificate,
    TrainingImage,
    TrainingModule,
    TrainingReport,
    TrainingSession,
)

Status = Training.Status
AppStatus = TrainingApplication.Status
ACTIVE_APPLICATION = (AppStatus.PENDING, AppStatus.UNDER_REVIEW, AppStatus.ACCEPTED, AppStatus.WAITLISTED)
EDITABLE = (Status.DRAFT, Status.PENDING_REVIEW, Status.PUBLISHED, Status.FULL)
IN_PROGRESS_EDITABLE = {"description", "program", "address", "end_date", "conditions", "locality_details"}
MAX_GALLERY = 6


# --------------------------------------------------------------------------
# Droits d'accès
# --------------------------------------------------------------------------
def is_org_owner(user, training: Training) -> bool:
    return bool(training.organization_id and training.organization.owner_id == user.pk)


def can_edit(user, training: Training) -> bool:
    """Créateur ou propriétaire du centre : modifier, publier, annuler."""
    return user.is_authenticated and (training.owner_id == user.pk or is_org_owner(user, training))


def can_manage(user, training: Training) -> bool:
    """Gérer les apprenants : en plus, le formateur responsable de la formation."""
    return can_edit(user, training) or (user.is_authenticated and training.trainer_id == user.pk)


def require_manage(user, training: Training) -> None:
    if not can_manage(user, training):
        # 404 : on ne révèle pas l'existence de la formation d'un autre.
        raise NotFound("Formation introuvable.")


def require_edit(user, training: Training) -> None:
    if not can_edit(user, training):
        if can_manage(user, training):
            raise PermissionDenied("Seul le créateur de la formation ou le centre peut effectuer cette action.")
        raise NotFound("Formation introuvable.")


def trainer_name(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.display_name or "Formateur"


# --------------------------------------------------------------------------
# Formations
# --------------------------------------------------------------------------
def accepted_count(training: Training) -> int:
    return training.applications.filter(status=AppStatus.ACCEPTED).count()


def sync_availability(training: Training) -> None:
    """Passe de PUBLIÉE à COMPLÈTE (et inversement) selon les places réellement occupées."""
    if training.status not in (Status.PUBLISHED, Status.FULL):
        return
    full = training.capacity > 0 and accepted_count(training) >= training.capacity
    wanted = Status.FULL if full else Status.PUBLISHED
    if wanted != training.status:
        training.status = wanted
        training.save(update_fields=["status", "updated_at"])


def _check_creator(user, as_center: bool):
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    if as_center:
        if not user.has_role(RoleCode.TRAINING_CENTER):
            raise PermissionDenied("Le rôle Centre de formation est nécessaire.", code="role_required")
        center = OrganizationProfile.objects.filter(
            owner=user, is_active=True, organization_type=OrganizationProfile.OrganizationType.TRAINING_CENTER
        ).first()
        if center is None:
            raise ValidationError({"organization": ["Créez d'abord le profil de votre centre de formation."]})
        return center
    if not user.has_role(RoleCode.TRAINER):
        raise PermissionDenied(
            "Activez le rôle Formateur indépendant (ou Centre de formation) pour publier une formation.",
            code="role_required",
        )
    return None


def _resolve_trainer(user, center, trainer_id):
    if not trainer_id or trainer_id == user.pk:
        return user
    if center is None:
        raise ValidationError({"trainer": ["Un formateur indépendant anime ses propres formations."]})
    member = (
        OrganizationMember.objects.filter(
            organization=center, user_id=trainer_id, status=OrganizationMember.Status.ACTIVE
        )
        .select_related("user")
        .first()
    )
    if member is None:
        raise ValidationError({"trainer": ["Ce formateur ne fait pas partie de votre centre."]})
    return member.user


def create_training(user, data: dict, *, as_center: bool = False) -> Training:
    center = _check_creator(user, as_center)
    skills = data.pop("skills", [])
    trainer = _resolve_trainer(user, center, data.pop("trainer", None))
    if center is None:
        TrainerProfile.objects.get_or_create(user=user)  # page publique du formateur
    training = Training.objects.create(
        owner=user,
        organization=center,
        trainer=trainer,
        slug=unique_slug(data["title"], model=Training),
        **data,
    )
    training.skills.set(skills)
    return training


def update_training(training: Training, user, data: dict) -> Training:
    require_edit(user, training)
    if training.status not in EDITABLE and training.status != Status.IN_PROGRESS:
        raise InvalidTransition("Cette formation n'est plus modifiable.")
    if training.status == Status.IN_PROGRESS:
        forbidden = set(data) - IN_PROGRESS_EDITABLE
        if forbidden:
            raise InvalidTransition(
                "Formation en cours : seuls la description, le programme, le lieu et la date de fin sont modifiables."
            )
    skills = data.pop("skills", None)
    trainer = data.pop("trainer", None)
    if trainer is not None:
        training.trainer = _resolve_trainer(user, training.organization, trainer)
    if "capacity" in data and data["capacity"] < accepted_count(training):
        raise ValidationError(
            {
                "capacity": [
                    f"{accepted_count(training)} apprenant(s) déjà accepté(s) : "
                    "le nombre de places ne peut pas être inférieur."
                ]
            }
        )
    changed_dates = any(
        field in data and data[field] != getattr(training, field) for field in ("start_date", "end_date")
    )
    previous = (training.start_date, training.end_date)
    for field, value in data.items():
        setattr(training, field, value)
    training.save()
    if skills is not None:
        training.skills.set(skills)
    sync_availability(training)
    if changed_dates and training.status != Status.DRAFT:
        _notify_applicants(
            training,
            NotificationType.TRAINING_UPDATE,
            "Changement de date",
            f"Les dates de « {training.title} » ont changé : {_dates(training)} (avant : {_dates_of(*previous)}).",
            ACTIVE_APPLICATION,
        )
    return training


def _dates_of(start, end) -> str:
    fmt = lambda d: d.strftime("%d/%m/%Y") if d else "?"  # noqa: E731
    return f"du {fmt(start)} au {fmt(end)}"


def _dates(training: Training) -> str:
    return _dates_of(training.start_date, training.end_date)


def publication_errors(training: Training) -> dict[str, list[str]]:
    """Informations obligatoires avant publication (liste précise de ce qui manque)."""
    errors: dict[str, list[str]] = {}

    def need(field, message, condition):
        if not condition:
            errors.setdefault(field, []).append(message)

    need("description", "Décrivez la formation (50 caractères minimum).", len(training.description.strip()) >= 50)
    need("objectives", "Indiquez les objectifs pédagogiques.", bool(training.objectives.strip()))
    need("program", "Détaillez le programme (20 caractères minimum).", len(training.program.strip()) >= 20)
    need("duration_hours", "Indiquez le nombre d'heures.", bool(training.duration_hours))
    need("capacity", "Indiquez le nombre de places (au moins 1).", training.capacity >= 1)
    need("start_date", "Indiquez la date de début.", bool(training.start_date))
    if training.start_date:
        need(
            "start_date",
            "La date de début ne peut pas être dans le passé.",
            training.start_date >= timezone.localdate(),
        )
        if training.end_date:
            need("end_date", "La date de fin doit suivre la date de début.", training.end_date >= training.start_date)
    need("end_date", "Indiquez la date de fin.", bool(training.end_date))
    if training.registration_deadline and training.start_date:
        need(
            "registration_deadline",
            "La date limite d'inscription doit précéder le début.",
            training.registration_deadline <= training.start_date,
        )
    if training.modality != Training.Modality.ONLINE:
        need(
            "address",
            "Indiquez le lieu de la formation (adresse ou localité).",
            bool(training.address.strip() or training.location_id),
        )
    return errors


def publish(training: Training, user) -> Training:
    require_edit(user, training)
    if training.status != Status.DRAFT:
        raise InvalidTransition("Seul un brouillon peut être publié.")
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    errors = publication_errors(training)
    if errors:
        raise ValidationError(errors, code="training_incomplete")
    if training.suspended_by_admin:
        raise PermissionDenied(
            "Cette formation a été suspendue par l'administration : contactez-la.", code="suspended_by_admin"
        )
    if training_requires_approval():
        training.status = Status.PENDING_REVIEW
        training.save(update_fields=["status", "updated_at"])
        return training
    return _go_public(training)


def _go_public(training: Training) -> Training:
    training.status = Status.PUBLISHED
    training.published_at = training.published_at or timezone.now()
    training.status_note = ""
    training.save(update_fields=["status", "published_at", "status_note", "updated_at"])
    sync_availability(training)
    return training


def approve(training: Training, admin) -> Training:
    if training.status != Status.PENDING_REVIEW:
        raise InvalidTransition("Cette formation n'est pas en attente de validation.")
    _go_public(training)
    record("training.approved", target=training, actor=admin)
    notify(
        training.owner,
        NotificationType.TRAINING_UPDATE,
        "Formation validée",
        f"« {training.title} » est publiée.",
        f"/espace-formateur/formations/{training.pk}",
    )
    return training


def reject_review(training: Training, admin, note: str) -> Training:
    if training.status != Status.PENDING_REVIEW:
        raise InvalidTransition("Cette formation n'est pas en attente de validation.")
    training.status, training.status_note = Status.DRAFT, note[:255]
    training.save(update_fields=["status", "status_note", "updated_at"])
    record("training.review_rejected", target=training, actor=admin, note=note)
    notify(
        training.owner,
        NotificationType.TRAINING_UPDATE,
        "Formation à corriger",
        note or f"« {training.title} » n'a pas été validée.",
        f"/espace-formateur/formations/{training.pk}",
    )
    return training


def admin_suspend(training: Training, admin, reason: str) -> Training:
    """Suspension par l'administration (formation litigieuse) : retrait du catalogue, non annulable par son auteur."""
    if training.status not in (Status.PENDING_REVIEW, Status.PUBLISHED, Status.FULL, Status.DRAFT):
        raise InvalidTransition("Cette formation ne peut pas être suspendue dans cet état.")
    training.status, training.suspended_by_admin = Status.DRAFT, True
    training.status_note = (reason or "Suspendue par l'administration.")[:255]
    training.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("training.suspended_by_admin", target=training, actor=admin, reason=reason)
    notify(
        training.owner,
        NotificationType.TRAINING_UPDATE,
        "Formation suspendue",
        training.status_note,
        f"/espace-formateur/formations/{training.pk}",
    )
    return training


def admin_restore(training: Training, admin) -> Training:
    if not training.suspended_by_admin:
        raise InvalidTransition("Cette formation n'est pas suspendue par l'administration.")
    training.suspended_by_admin, training.status_note = False, ""
    training.save(update_fields=["suspended_by_admin", "status_note", "updated_at"])
    record("training.restored_by_admin", target=training, actor=admin)
    notify(
        training.owner,
        NotificationType.TRAINING_UPDATE,
        "Formation rétablie",
        "Vous pouvez de nouveau la publier.",
        f"/espace-formateur/formations/{training.pk}",
    )
    return training


def suspend(training: Training, user) -> Training:
    """« Suspendre » : retire la formation du catalogue (retour en brouillon)."""
    require_edit(user, training)
    if training.status not in (Status.PENDING_REVIEW, Status.PUBLISHED, Status.FULL):
        raise InvalidTransition("Seule une formation publiée ou en attente peut être suspendue.")
    training.status = Status.DRAFT
    training.save(update_fields=["status", "updated_at"])
    return training


def archive(training: Training, user) -> Training:
    require_edit(user, training)
    if training.status not in (Status.DRAFT, Status.COMPLETED, Status.CANCELLED):
        raise InvalidTransition("Seule une formation en brouillon, terminée ou annulée peut être archivée.")
    training.status = Status.ARCHIVED
    training.save(update_fields=["status", "updated_at"])
    return training


def delete_training(training: Training, user) -> None:
    require_edit(user, training)
    if training.status != Status.DRAFT or training.applications.exists():
        raise InvalidTransition("Seul un brouillon sans candidature peut être supprimé ; sinon archivez ou annulez.")
    for image in training.images.all():
        files.delete_file(image.image)
    files.delete_file(training.cover_image)
    training.delete()


def _notify_applicants(training, type_, title, body, statuses, exclude=None) -> int:
    learners = [
        a.learner
        for a in training.applications.filter(status__in=statuses).select_related("learner")
        if a.learner_id != exclude
    ]
    return notify_many(learners, type_, title, body, f"/mes-formations/{training.pk}", {"training": str(training.pk)})


def cancel(training: Training, user, reason: str = "") -> Training:
    require_edit(user, training)
    if training.status not in (Status.PENDING_REVIEW, Status.PUBLISHED, Status.FULL, Status.IN_PROGRESS):
        raise InvalidTransition("Cette formation ne peut pas être annulée.")
    training.status, training.status_note = Status.CANCELLED, reason[:255]
    training.save(update_fields=["status", "status_note", "updated_at"])
    _notify_applicants(
        training,
        NotificationType.TRAINING_UPDATE,
        "Formation annulée",
        f"« {training.title} » est annulée." + (f" Motif : {reason}" if reason else ""),
        ACTIVE_APPLICATION,
    )
    record("training.cancelled", target=training, actor=user, reason=reason)
    return training


def start(training: Training, user) -> Training:
    require_manage(user, training)
    if training.status not in (Status.PUBLISHED, Status.FULL):
        raise InvalidTransition("Seule une formation publiée peut démarrer.")
    if accepted_count(training) == 0:
        raise InvalidTransition("Acceptez au moins un apprenant avant de démarrer la formation.")
    with transaction.atomic():
        training.status = Status.IN_PROGRESS
        training.save(update_fields=["status", "updated_at"])
        # Les inscriptions sont closes : les candidatures non acceptées sont clôturées proprement.
        leftovers = training.applications.filter(
            status__in=(AppStatus.PENDING, AppStatus.UNDER_REVIEW, AppStatus.WAITLISTED)
        )
        learners = [a.learner for a in leftovers.select_related("learner")]
        leftovers.update(
            status=AppStatus.REJECTED,
            decision_note="Les inscriptions sont closes : la formation a démarré.",
            decided_at=timezone.now(),
        )
    notify_many(
        learners,
        NotificationType.TRAINING_DECISION,
        "Candidature clôturée",
        f"« {training.title} » a démarré sans votre inscription.",
        f"/mes-formations/{training.pk}",
    )
    _notify_applicants(
        training,
        NotificationType.TRAINING_UPDATE,
        "La formation démarre",
        f"« {training.title} » commence.",
        (AppStatus.ACCEPTED,),
    )
    return training


def complete(training: Training, user) -> Training:
    require_manage(user, training)
    if training.status != Status.IN_PROGRESS:
        raise InvalidTransition("Seule une formation en cours peut être terminée.")
    training.status = Status.COMPLETED
    training.save(update_fields=["status", "updated_at"])
    _notify_applicants(
        training,
        NotificationType.TRAINING_UPDATE,
        "Formation terminée",
        f"« {training.title} » est terminée.",
        (AppStatus.ACCEPTED,),
    )
    return training


def set_cover(training: Training, user, upload) -> None:
    require_edit(user, training)
    files.replace_image(training, "cover_image", upload)


def add_gallery_image(training: Training, user, upload) -> TrainingImage:
    require_edit(user, training)
    if training.images.count() >= MAX_GALLERY:
        raise ValidationError({"image": [f"{MAX_GALLERY} images au maximum."]})
    image = TrainingImage.objects.create(training=training, position=training.images.count())
    try:
        files.replace_image(image, "image", upload)
    except Exception:
        image.delete()  # fichier refusé : pas de ligne orpheline
        raise
    return image


def remove_gallery_image(training: Training, user, image_id) -> None:
    require_edit(user, training)
    image = training.images.filter(pk=image_id).first()
    if image is None:
        raise NotFound("Image introuvable.")
    files.delete_file(image.image)
    image.delete()


def report_training(user, training: Training, reason: str, details: str = "") -> TrainingReport:
    if training.status not in Training.PUBLIC_STATUSES:
        raise NotFound("Formation introuvable.")
    try:
        with transaction.atomic():
            return TrainingReport.objects.create(training=training, reporter=user, reason=reason, details=details)
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà signalé cette formation.", code="already_reported") from exc


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
def apply(user, training: Training, data: dict) -> TrainingApplication:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    if not user.has_role(RoleCode.LEARNER):
        raise PermissionDenied("Activez le rôle Apprenant pour postuler à une formation.", code="role_required")
    if can_manage(user, training):
        raise PermissionDenied("Vous ne pouvez pas postuler à votre propre formation.", code="own_training")
    if training.status == Status.FULL:
        raise InvalidTransition("Cette formation est complète.", code="training_full")
    if training.status != Status.PUBLISHED:
        raise InvalidTransition("Cette formation n'accepte pas d'inscriptions.", code="registration_closed")
    today = timezone.localdate()
    if (training.registration_deadline and today > training.registration_deadline) or (
        training.start_date and today > training.start_date
    ):
        raise InvalidTransition("Les inscriptions à cette formation sont closes.", code="registration_closed")
    try:
        with transaction.atomic():
            existing = TrainingApplication.objects.select_for_update().filter(training=training, learner=user).first()
            if existing is None:
                application = TrainingApplication.objects.create(training=training, learner=user, **data)
            elif existing.status == AppStatus.CANCELLED:
                for field, value in data.items():
                    setattr(existing, field, value)
                existing.status, existing.decision_note, existing.decided_at = AppStatus.PENDING, "", None
                existing.save()
                application = existing
            else:
                raise Conflict("Vous avez déjà postulé à cette formation.", code="application_exists")
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà postulé à cette formation.", code="application_exists") from exc
    recipients = {training.owner, training.trainer} | (
        {training.organization.owner} if training.organization_id else set()
    )
    notify_many(
        recipients,
        NotificationType.TRAINING_APPLICATION,
        "Nouvelle candidature",
        f"{_learner_label(user)} a postulé à « {training.title} ».",
        f"/espace-formateur/formations/{training.pk}/candidatures",
        {"training": str(training.pk)},
    )
    return application


def _learner_label(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or "Un apprenant"


def cancel_application(application: TrainingApplication, user) -> TrainingApplication:
    if application.learner_id != user.pk:
        raise NotFound("Candidature introuvable.")
    training = application.training
    if application.status not in ACTIVE_APPLICATION:
        raise InvalidTransition("Cette candidature ne peut plus être annulée.")
    if training.status in (Status.IN_PROGRESS, Status.COMPLETED):
        raise InvalidTransition("La formation a commencé : contactez le formateur.")
    application.status = AppStatus.CANCELLED
    application.save(update_fields=["status", "updated_at"])
    sync_availability(training)
    notify_many(
        {training.trainer, training.owner},
        NotificationType.TRAINING_APPLICATION,
        "Candidature annulée",
        f"{_learner_label(user)} a annulé sa candidature à « {training.title} ».",
        f"/espace-formateur/formations/{training.pk}/candidatures",
    )
    return application


TRANSITIONS = {
    AppStatus.PENDING: {"review", "accept", "reject", "waitlist"},
    AppStatus.UNDER_REVIEW: {"accept", "reject", "waitlist"},
    AppStatus.WAITLISTED: {"accept", "reject"},
    AppStatus.ACCEPTED: {"reject"},
}
RESULT = {
    "review": AppStatus.UNDER_REVIEW,
    "accept": AppStatus.ACCEPTED,
    "reject": AppStatus.REJECTED,
    "waitlist": AppStatus.WAITLISTED,
}
DECISION_TEXT = {
    "review": ("Candidature en cours d'examen", "Votre candidature à « {t} » est en cours d'examen."),
    "accept": ("Candidature acceptée", "Bonne nouvelle : vous êtes accepté(e) à « {t} »."),
    "reject": ("Candidature refusée", "Votre candidature à « {t} » n'a pas été retenue."),
    "waitlist": ("Liste d'attente", "Vous êtes sur liste d'attente pour « {t} »."),
}


def decide(application: TrainingApplication, user, decision: str, note: str = "") -> TrainingApplication:
    with transaction.atomic():
        training = Training.objects.select_for_update().get(pk=application.training_id)
        require_manage(user, training)
        application = (
            TrainingApplication.objects.select_for_update().select_related("learner", "training").get(pk=application.pk)
        )
        if training.status not in (Status.PUBLISHED, Status.FULL):
            raise InvalidTransition(
                "Les candidatures ne peuvent plus être traitées : la formation n'est plus ouverte aux inscriptions."
            )
        if decision not in TRANSITIONS.get(application.status, set()):
            raise InvalidTransition("Cette décision n'est pas possible pour l'état actuel de la candidature.")
        if (
            decision == "accept"
            and training.applications.filter(status=AppStatus.ACCEPTED).count() >= training.capacity
        ):
            raise Conflict(
                "Toutes les places sont prises : placez le candidat en liste d'attente.", code="training_full"
            )
        application.status = RESULT[decision]
        application.decision_note = note[:255]
        application.decided_at, application.decided_by = timezone.now(), user
        application.save(update_fields=["status", "decision_note", "decided_at", "decided_by", "updated_at"])
        training.refresh_from_db()
        sync_availability(training)
    title, body = DECISION_TEXT[decision]
    notify(
        application.learner,
        NotificationType.TRAINING_DECISION,
        title,
        body.format(t=training.title) + (f" Message : {note}" if note else ""),
        f"/mes-formations/{training.pk}",
        {"training": str(training.pk), "application": str(application.pk)},
    )
    record("training.application_decided", target=application, actor=user, decision=decision)
    return application


def set_remarks(application: TrainingApplication, user, remarks: str) -> TrainingApplication:
    require_manage(user, application.training)
    application.trainer_remarks = remarks
    application.save(update_fields=["trainer_remarks", "updated_at"])
    return application


# --------------------------------------------------------------------------
# Modules et progression
# --------------------------------------------------------------------------
def _check_open_for_content(training: Training) -> None:
    if training.status in (Status.COMPLETED, Status.CANCELLED, Status.ARCHIVED):
        raise InvalidTransition("Cette formation est close : ses modules ne sont plus modifiables.")


def create_module(training: Training, user, data: dict) -> TrainingModule:
    require_manage(user, training)
    _check_open_for_content(training)
    position = (training.modules.aggregate(m=Max("position"))["m"] or 0) + 1
    module = TrainingModule.objects.create(training=training, position=position, **data)
    if module.status == TrainingModule.Status.AVAILABLE:
        _announce_module(module)
    return module


def update_module(module: TrainingModule, user, data: dict) -> TrainingModule:
    require_manage(user, module.training)
    _check_open_for_content(module.training)
    was_available = module.status == TrainingModule.Status.AVAILABLE
    for field, value in data.items():
        setattr(module, field, value)
    module.save()
    if not was_available and module.status == TrainingModule.Status.AVAILABLE:
        _announce_module(module)
    if was_available and module.status != TrainingModule.Status.AVAILABLE and module.progress.exists():
        raise InvalidTransition("Ce module a déjà été suivi par des apprenants : il ne peut pas être masqué.")
    return module


def _announce_module(module: TrainingModule) -> None:
    _notify_applicants(
        module.training,
        NotificationType.TRAINING_MODULE,
        "Nouveau module disponible",
        f"Le module « {module.title} » est disponible dans « {module.training.title} ».",
        (AppStatus.ACCEPTED,),
    )


def delete_module(module: TrainingModule, user) -> None:
    require_manage(user, module.training)
    if module.progress.exists():
        raise InvalidTransition("Ce module a déjà été suivi par des apprenants : il ne peut pas être supprimé.")
    module.delete()


def reorder_modules(training: Training, user, ordered_ids: list) -> list[TrainingModule]:
    require_manage(user, training)
    _check_open_for_content(training)
    modules = {str(m.pk): m for m in training.modules.all()}
    if sorted(map(str, ordered_ids)) != sorted(modules):
        raise ValidationError({"ids": ["La liste doit contenir exactement tous les modules de la formation."]})
    for position, module_id in enumerate(ordered_ids, start=1):
        TrainingModule.objects.filter(pk=module_id).update(position=position)
    return list(training.modules.all())


def progress_of(application: TrainingApplication) -> dict:
    """Progression réelle : modules disponibles terminés / modules disponibles (pas de pourcentage inventé)."""
    available = application.training.modules.filter(status=TrainingModule.Status.AVAILABLE)
    total = available.count()
    done = application.module_progress.filter(module__in=available).count()
    return {"completed": done, "total": total, "percentage": round(100 * done / total) if total else None}


def mark_module(application: TrainingApplication, module: TrainingModule, user, completed: bool = True, note: str = ""):
    training = application.training
    require_manage(user, training)
    if module.training_id != training.pk:
        raise ValidationError({"module": ["Ce module n'appartient pas à cette formation."]})
    if application.status != AppStatus.ACCEPTED:
        raise InvalidTransition("Seul un apprenant accepté a une progression.")
    if training.status != Status.IN_PROGRESS:
        raise InvalidTransition("La progression se suit pendant la formation (statut « En cours »).")
    if module.status != TrainingModule.Status.AVAILABLE:
        raise InvalidTransition("Ce module n'est pas encore disponible.")
    if completed:
        ModuleProgress.objects.get_or_create(
            application=application, module=module, defaults={"completed_by": user, "note": note[:255]}
        )
    else:
        ModuleProgress.objects.filter(application=application, module=module).delete()
    return progress_of(application)


def mark_module_for_all(module: TrainingModule, user) -> int:
    training = module.training
    require_manage(user, training)
    if training.status != Status.IN_PROGRESS or module.status != TrainingModule.Status.AVAILABLE:
        raise InvalidTransition("Le module doit être disponible et la formation en cours.")
    created = 0
    for application in training.applications.filter(status=AppStatus.ACCEPTED):
        _, was_created = ModuleProgress.objects.get_or_create(
            application=application, module=module, defaults={"completed_by": user}
        )
        created += was_created
    return created


# --------------------------------------------------------------------------
# Séances et présences
# --------------------------------------------------------------------------
def create_session(training: Training, user, data: dict) -> TrainingSession:
    require_manage(user, training)
    _check_open_for_content(training)
    if training.modality == Training.Modality.ONLINE:
        raise InvalidTransition("Le suivi des présences concerne les formations présentielles ou hybrides.")
    return TrainingSession.objects.create(training=training, **data)


def record_attendance(session: TrainingSession, user, records: list[dict]) -> list[TrainingAttendance]:
    training = session.training
    require_manage(user, training)
    if training.status not in (Status.IN_PROGRESS, Status.COMPLETED):
        raise InvalidTransition("Les présences s'enregistrent une fois la formation démarrée.")
    valid = {a.pk: a for a in training.applications.filter(status=AppStatus.ACCEPTED)}
    saved = []
    with transaction.atomic():
        for record_ in records:
            application = valid.get(record_["application"])
            if application is None:
                raise ValidationError({"records": ["Chaque apprenant doit être accepté dans cette formation."]})
            attendance, _ = TrainingAttendance.objects.update_or_create(
                session=session,
                application=application,
                defaults={"status": record_["status"], "note": record_.get("note", "")[:255], "recorded_by": user},
            )
            saved.append(attendance)
    return saved


def attendance_summary(application: TrainingApplication) -> dict:
    counts = application.attendance.aggregate(
        present=Count("id", filter=Q(status="PRESENT")),
        late=Count("id", filter=Q(status="LATE")),
        absent=Count("id", filter=Q(status="ABSENT")),
        excused=Count("id", filter=Q(status="EXCUSED")),
    )
    counts["sessions"] = application.training.sessions.count()
    return counts


# --------------------------------------------------------------------------
# Fin de formation, compétences, attestations
# --------------------------------------------------------------------------
def complete_application(application: TrainingApplication, user, skills: list[dict]) -> TrainingApplication:
    """Le formateur valide la fin de formation d'un apprenant et les compétences réellement acquises."""
    training = application.training
    require_manage(user, training)
    if application.status != AppStatus.ACCEPTED:
        raise InvalidTransition("Seul un apprenant accepté peut terminer la formation.")
    if training.status not in (Status.IN_PROGRESS, Status.COMPLETED):
        raise InvalidTransition("La fin de formation se valide une fois la formation démarrée.")
    taught = set(training.skills.values_list("pk", flat=True))
    with transaction.atomic():
        first_time = application.completed_at is None
        if first_time:
            application.completed_at, application.completed_by = timezone.now(), user
            application.save(update_fields=["completed_at", "completed_by", "updated_at"])
        for item in skills:
            skill = item["skill"]
            if taught and skill.pk not in taught:
                raise ValidationError({"skills": [f"« {skill.name} » ne fait pas partie des compétences enseignées."]})
            AcquiredSkill.objects.update_or_create(
                application=application,
                skill=skill,
                defaults={
                    "learner": application.learner,
                    "training": training,
                    "organization": training.organization,
                    "level": item.get("level", ""),
                    "acquired_at": timezone.localdate(),
                    "validated_by": user,
                },
            )
    if first_time:
        notify(
            application.learner,
            NotificationType.TRAINING_UPDATE,
            "Fin de formation validée",
            f"Votre formation « {training.title} » est validée. Vos compétences sont enregistrées.",
            f"/mes-formations/{training.pk}",
        )
        record("training.application_completed", target=application, actor=user)
    return application


def set_skill_visibility(learner, skill_id: int, public: bool) -> AcquiredSkill:
    acquired = AcquiredSkill.objects.filter(pk=skill_id, learner=learner).first()
    if acquired is None:
        raise NotFound("Compétence introuvable.")
    acquired.is_public = public
    acquired.save(update_fields=["is_public"])
    return acquired


CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans caractères ambigus (0/O, 1/I)


def new_certificate_code() -> str:
    while True:
        raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(10))
        code = f"ART-{raw[:5]}-{raw[5:]}"
        if not TrainingCertificate.objects.filter(code=code).exists():
            return code


def issue_certificate(application: TrainingApplication, user) -> TrainingCertificate:
    training = application.training
    require_manage(user, training)
    if application.completed_at is None:
        raise InvalidTransition("Validez d'abord la fin de formation de l'apprenant.", code="completion_not_validated")
    if TrainingCertificate.objects.filter(application=application).exists():
        raise Conflict("Une attestation a déjà été délivrée.", code="certificate_exists")
    skills = [
        {"name": a.skill.name, "level": a.get_level_display()}
        for a in application.acquired_skills.select_related("skill")
    ]
    snapshot = {
        "learner_name": _learner_label(application.learner),
        "training_title": training.title,
        "provider_name": training.provider_name,
        "trainer_name": trainer_name(training.trainer),
        "start_date": training.start_date.isoformat() if training.start_date else None,
        "end_date": training.end_date.isoformat() if training.end_date else None,
        "duration_hours": training.duration_hours,
        "skills": skills,
    }
    certificate = TrainingCertificate.objects.create(
        application=application, code=new_certificate_code(), issued_by=user, snapshot=snapshot
    )
    notify(
        application.learner,
        NotificationType.TRAINING_CERTIFICATE,
        "Attestation disponible",
        f"Votre attestation pour « {training.title} » est disponible au téléchargement.",
        "/mes-attestations",
        {"certificate": str(certificate.pk)},
    )
    record("training.certificate_issued", target=certificate, actor=user, code=certificate.code)
    return certificate


def revoke_certificate(certificate: TrainingCertificate, admin, reason: str) -> TrainingCertificate:
    certificate.revoked_at, certificate.revoked_reason = timezone.now(), reason[:255]
    certificate.save(update_fields=["revoked_at", "revoked_reason"])
    record("training.certificate_revoked", target=certificate, actor=admin, reason=reason)
    return certificate


def find_certificate(code: str) -> TrainingCertificate:
    certificate = TrainingCertificate.objects.filter(code=(code or "").strip().upper()).first()
    if certificate is None:
        raise NotFound("Aucune attestation ne correspond à cet identifiant.", code="certificate_not_found")
    return certificate


# --------------------------------------------------------------------------
# Tâches planifiées
# --------------------------------------------------------------------------
def send_start_reminders() -> int:
    """Rappel unique aux apprenants acceptés : la formation commence dans quelques jours."""
    today = timezone.localdate()
    horizon = today + timedelta(days=settings.TRAINING_REMINDER_DAYS)
    sent = 0
    for training in Training.objects.filter(
        status__in=(Status.PUBLISHED, Status.FULL),
        start_date__gte=today,
        start_date__lte=horizon,
        reminder_sent_at__isnull=True,
    ):
        sent += _notify_applicants(
            training,
            NotificationType.TRAINING_REMINDER,
            "Votre formation commence bientôt",
            f"« {training.title} » commence le {training.start_date:%d/%m/%Y}.",
            (AppStatus.ACCEPTED,),
        )
        training.reminder_sent_at = timezone.now()
        training.save(update_fields=["reminder_sent_at"])
    return sent
