"""
Profils d'organisations (centres de formation, entreprises, ateliers, associations…).

Phase 3 : une organisation a un propriétaire (le compte qui l'a créée). La gestion de
plusieurs membres (OrganizationMember) sera ajoutée sans modifier ce modèle.
"""

from django.conf import settings
from django.db import models

from apps.accounts.validators import validate_e164
from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location


class OrganizationProfile(UUIDPrimaryKeyModel, TimeStampedModel):
    class OrganizationType(models.TextChoices):
        TRAINING_CENTER = "TRAINING_CENTER", "Centre de formation"
        COMPANY = "COMPANY", "Entreprise"
        WORKSHOP = "WORKSHOP", "Atelier"
        ASSOCIATION = "ASSOCIATION", "Association"
        COOPERATIVE = "COOPERATIVE", "Coopérative"
        OTHER = "OTHER", "Autre"

    class VerificationStatus(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Non vérifiée"
        PENDING = "PENDING", "Vérification en cours"
        VERIFIED = "VERIFIED", "Vérifiée"
        REJECTED = "REJECTED", "Non confirmée"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_organizations")
    organization_name = models.CharField("nom", max_length=150)
    slug = models.SlugField(max_length=80, unique=True)
    organization_type = models.CharField("type", max_length=16, choices=OrganizationType.choices)
    description = models.TextField("description", max_length=3000, blank=True)
    logo = models.ImageField("logo", upload_to="organizations/logos/", blank=True)
    cover_image = models.ImageField("image de couverture", upload_to="organizations/covers/", blank=True)
    phone_number = models.CharField("téléphone public", max_length=16, blank=True, validators=[validate_e164])
    email = models.EmailField("e-mail public", blank=True)
    website = models.URLField("site web", blank=True)
    address = models.CharField("adresse", max_length=255, blank=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    locality_details = models.CharField("quartier ou village (saisie libre)", max_length=120, blank=True)
    registration_number = models.CharField(
        "numéro d'immatriculation (RCCM, agrément…)",
        max_length=60,
        blank=True,
        help_text="Déclaratif ; non vérifié tant que le statut n'est pas « Vérifiée ».",
    )
    verification_status = models.CharField(
        "statut de vérification",
        max_length=10,
        choices=VerificationStatus.choices,
        default=VerificationStatus.UNVERIFIED,
    )
    is_active = models.BooleanField("active", default=True)

    class Meta:
        verbose_name = "organisation"
        verbose_name_plural = "organisations"
        ordering = ["organization_name"]

    def __str__(self) -> str:
        return self.organization_name


class OrganizationMember(UUIDPrimaryKeyModel, TimeStampedModel):
    """
    Formateur rattaché à une organisation (phase 5). Le propriétaire invite, l'invité accepte ou refuse :
    personne n'est rattaché à un centre sans son accord.
    """

    class Status(models.TextChoices):
        INVITED = "INVITED", "Invitation envoyée"
        ACTIVE = "ACTIVE", "Membre actif"
        DECLINED = "DECLINED", "Invitation refusée"
        REMOVED = "REMOVED", "Retiré"

    organization = models.ForeignKey(OrganizationProfile, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="organization_memberships"
    )
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.INVITED)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "membre d'organisation"
        verbose_name_plural = "membres d'organisation"
        constraints = [models.UniqueConstraint(fields=["organization", "user"], name="organizations_unique_member")]

    def __str__(self) -> str:
        return f"{self.user} — {self.organization} ({self.get_status_display()})"
