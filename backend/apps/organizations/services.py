"""
Règles des profils d'organisation (phase 3 : une organisation par propriétaire).

Création :
- téléphone du compte vérifié ;
- au moins un des rôles PROFESSIONAL, TRAINER, TRAINING_CENTER ou RECRUITER ;
- le type « Centre de formation » exige le rôle TRAINING_CENTER (soumis à validation).
Le statut de vérification n'est modifiable que par l'administration.
"""

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.roles import RoleCode
from apps.administration.services import record
from apps.core import files
from apps.profiles.services import unique_slug

from .models import OrganizationProfile

Type = OrganizationProfile.OrganizationType
ORGANIZATION_ROLES = (RoleCode.PROFESSIONAL, RoleCode.TRAINER, RoleCode.TRAINING_CENTER, RoleCode.RECRUITER)


def check_can_own(user, organization_type: str) -> None:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    if not user.has_role(*ORGANIZATION_ROLES):
        raise PermissionDenied(
            "Activez un rôle professionnel, formateur, centre de formation ou recruteur pour créer une organisation.",
            code="role_required",
        )
    if organization_type == Type.TRAINING_CENTER and not user.has_role(RoleCode.TRAINING_CENTER):
        raise PermissionDenied(
            "Le type « Centre de formation » nécessite le rôle Centre de formation (validé par l'administration).",
            code="role_required",
        )


def get_own_organization(user) -> OrganizationProfile:
    organization = OrganizationProfile.objects.filter(owner=user, is_active=True).select_related("location").first()
    if organization is None:
        raise NotFound("Vous n'avez pas encore d'organisation.", code="organization_not_found")
    return organization


def create_organization(user, data: dict) -> OrganizationProfile:
    check_can_own(user, data["organization_type"])
    if OrganizationProfile.objects.filter(owner=user, is_active=True).exists():
        raise Conflict("Vous gérez déjà une organisation.", code="organization_exists")
    return OrganizationProfile.objects.create(
        owner=user, slug=unique_slug(data["organization_name"], model=OrganizationProfile), **data
    )


def update_organization(organization: OrganizationProfile, user, data: dict) -> OrganizationProfile:
    if "organization_type" in data and data["organization_type"] != organization.organization_type:
        check_can_own(user, data["organization_type"])
    for field, value in data.items():
        setattr(organization, field, value)
    organization.save()
    return organization


IMAGE_FIELDS = {"logo": "logo", "cover": "cover_image"}


def set_image(organization: OrganizationProfile, kind: str, upload) -> None:
    if kind not in IMAGE_FIELDS:
        raise ValidationError({"kind": ["Valeurs possibles : logo, cover."]})
    files.replace_image(organization, IMAGE_FIELDS[kind], upload)


def set_verification_status(organization: OrganizationProfile, status: str, admin) -> None:
    previous = organization.verification_status
    organization.verification_status = status
    organization.save(update_fields=["verification_status", "updated_at"])
    record("organization.verification_status", target=organization, actor=admin, previous=previous, new=status)
