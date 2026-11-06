"""
Règles métier des profils professionnels et formateurs.

Les vues valident les entrées puis appellent ces fonctions ; toute modification
recalcule la complétion du profil.
"""

import secrets

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.roles import RoleCode
from apps.administration.services import record
from apps.core import files

from .completion import refresh_completion
from .models import ProfessionalProfile, TrainerProfile

Visibility = ProfessionalProfile.Visibility
RESERVED_SLUGS = {"me", "moi", "nouveau", "admin"}
MAX_SKILLS = 30
MAX_SERVICE_AREAS = 30
MAX_EXPERIENCES = 30
MAX_QUALIFICATIONS = 30


# --------------------------------------------------------------------------
# Création et identité publique
# --------------------------------------------------------------------------
def require_role(user, role: str, message: str) -> None:
    if not user.has_role(role):
        raise PermissionDenied(message, code="role_required")


def unique_slug(base: str, model=ProfessionalProfile) -> str:
    """Adresse lisible (« ama-mensah »), suffixée si déjà prise (« ama-mensah-2 »)."""
    base = slugify(base)[:60].strip("-") or "professionnel"
    if base in RESERVED_SLUGS:
        base = f"{base}-pro"
    candidate, counter = base, 2
    while model.objects.filter(slug=candidate).exists():
        candidate = f"{base}-{counter}"
        counter += 1
        if counter > 50:  # cas extrême : suffixe aléatoire
            candidate = f"{base}-{secrets.token_hex(3)}"
    return candidate


def create_professional_profile(user) -> ProfessionalProfile:
    require_role(user, RoleCode.PROFESSIONAL, "Activez d'abord le rôle « Professionnel » dans votre espace.")
    if ProfessionalProfile.objects.filter(user=user).exists():
        raise Conflict("Vous avez déjà un profil professionnel.", code="profile_exists")
    name = user.display_name or user.get_full_name()
    with transaction.atomic():
        profile = ProfessionalProfile.objects.create(user=user, slug=unique_slug(name))
    refresh_completion(profile)
    return profile


def get_own_profile(user) -> ProfessionalProfile:
    profile = ProfessionalProfile.objects.filter(user=user).select_related("main_profession__category").first()
    if profile is None:
        raise NotFound("Vous n'avez pas encore de profil professionnel.", code="profile_not_found")
    return profile


# --------------------------------------------------------------------------
# Publication
# --------------------------------------------------------------------------
def publication_requirements(profile: ProfessionalProfile) -> list[dict]:
    """Conditions minimales de publication (distinctes de la complétion, plus exigeante)."""
    user = profile.user
    return [
        {"key": "role", "label": "Rôle « Professionnel » actif", "done": user.has_role(RoleCode.PROFESSIONAL)},
        {"key": "phone_verified", "label": "Numéro de téléphone vérifié", "done": user.phone_verified},
        {
            "key": "professional_title",
            "label": "Intitulé professionnel",
            "done": bool(profile.professional_title.strip()),
        },
        {"key": "short_description", "label": "Description courte", "done": bool(profile.short_description.strip())},
        {"key": "main_profession", "label": "Métier principal", "done": profile.main_profession_id is not None},
        {"key": "region", "label": "Région", "done": profile.region_id is not None},
    ]


def publish(profile: ProfessionalProfile, actor) -> ProfessionalProfile:
    if profile.visibility_status == Visibility.SUSPENDED:
        raise PermissionDenied(
            "Ce profil est suspendu par l'administration et ne peut pas être publié.", code="profile_suspended"
        )
    missing = [item["label"] for item in publication_requirements(profile) if not item["done"]]
    if missing:
        raise ValidationError(
            {"non_field_errors": [f"Pour publier votre profil, complétez : {', '.join(missing)}."]},
            code="profile_incomplete",
        )
    profile.visibility_status = Visibility.PUBLISHED
    profile.published_at = profile.published_at or timezone.now()
    profile.save(update_fields=["visibility_status", "published_at", "updated_at"])
    return profile


def unpublish(profile: ProfessionalProfile) -> ProfessionalProfile:
    if profile.visibility_status == Visibility.SUSPENDED:
        raise PermissionDenied("Ce profil est suspendu par l'administration.", code="profile_suspended")
    profile.visibility_status = Visibility.DRAFT
    profile.save(update_fields=["visibility_status", "updated_at"])
    return profile


def suspend(profile: ProfessionalProfile, admin, reason: str) -> None:
    profile.visibility_status = Visibility.SUSPENDED
    profile.suspension_reason = reason[:255]
    profile.save(update_fields=["visibility_status", "suspension_reason", "updated_at"])
    record("profile.suspended", target=profile, actor=admin, reason=reason)


def restore(profile: ProfessionalProfile, admin) -> None:
    profile.visibility_status = Visibility.DRAFT
    profile.suspension_reason = ""
    profile.save(update_fields=["visibility_status", "suspension_reason", "updated_at"])
    record("profile.restored", target=profile, actor=admin)


def is_publicly_visible(profile: ProfessionalProfile) -> bool:
    user = profile.user
    return profile.visibility_status == Visibility.PUBLISHED and user.is_active and user.has_role(RoleCode.PROFESSIONAL)


# --------------------------------------------------------------------------
# Photos
# --------------------------------------------------------------------------
PHOTO_FIELDS = {
    "profile": ("profile_photo", "profile_photo_thumbnail"),
    "cover": ("cover_photo", None),
}


def set_photo(profile: ProfessionalProfile, kind: str, upload) -> None:
    if kind not in PHOTO_FIELDS:
        raise ValidationError({"kind": ["Valeurs possibles : profile, cover."]})
    field, thumbnail = PHOTO_FIELDS[kind]
    files.replace_image(profile, field, upload, thumbnail)
    refresh_completion(profile)


def remove_photo(profile: ProfessionalProfile, kind: str) -> None:
    if kind not in PHOTO_FIELDS:
        raise ValidationError({"kind": ["Valeurs possibles : profile, cover."]})
    field, thumbnail = PHOTO_FIELDS[kind]
    files.clear_image(profile, field, thumbnail)
    refresh_completion(profile)


# --------------------------------------------------------------------------
# Disponibilité
# --------------------------------------------------------------------------
def update_availability(profile: ProfessionalProfile, data: dict) -> ProfessionalProfile:
    for field, value in data.items():
        setattr(profile, field, value)
    Availability = ProfessionalProfile.Availability
    profile.is_available = profile.availability_status in (
        Availability.AVAILABLE,
        Availability.PART_TIME,
        Availability.MISSIONS_ONLY,
    )
    if profile.availability_status != Availability.FROM_DATE:
        profile.available_from = None
    profile.availability_updated_at = timezone.now()
    profile.save()
    refresh_completion(profile)
    return profile


# --------------------------------------------------------------------------
# Limites des listes
# --------------------------------------------------------------------------
def check_limit(queryset, maximum: int, label: str) -> None:
    if queryset.count() >= maximum:
        raise ValidationError({"non_field_errors": [f"Vous avez atteint le nombre maximal de {label} ({maximum})."]})


# --------------------------------------------------------------------------
# Profil formateur
# --------------------------------------------------------------------------
def create_trainer_profile(user) -> TrainerProfile:
    require_role(user, RoleCode.TRAINER, "Activez d'abord le rôle « Formateur indépendant » dans votre espace.")
    if TrainerProfile.objects.filter(user=user).exists():
        raise Conflict("Vous avez déjà un profil formateur.", code="profile_exists")
    return TrainerProfile.objects.create(
        user=user, professional_profile=ProfessionalProfile.objects.filter(user=user).first()
    )
