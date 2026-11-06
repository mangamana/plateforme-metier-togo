"""
Demandes de services publiées par les clients.

Cycle de vie (docs/phase-4.md) :

    BROUILLON ──publier──▶ PUBLIÉE ──(le client accepte une proposition)──▶ PRESTATAIRE_SÉLECTIONNÉ
                              │                                                   │ le prestataire démarre
                              │ expiration                                        ▼
                              ▼                                              EN_COURS ──(le client confirme)──▶ TERMINÉE
                           EXPIRÉE
    Annulation possible tant que la demande n'est pas terminée : ANNULÉE.

Confidentialité : l'adresse précise (`address_details`) n'est visible que du client et du
prestataire sélectionné ; le téléphone et l'e-mail du client ne sont jamais exposés.
"""

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.professions.models import Profession, ProfessionCategory, ProfessionSpecialty


def private_storage():
    return storages["private"]


class ServiceRequest(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PUBLISHED = "PUBLISHED", "Publiée"
        PROVIDER_SELECTED = "PROVIDER_SELECTED", "Prestataire sélectionné"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        COMPLETED = "COMPLETED", "Terminée"
        CANCELLED = "CANCELLED", "Annulée"
        EXPIRED = "EXPIRED", "Expirée"

    class Urgency(models.TextChoices):
        LOW = "LOW", "Pas pressé"
        NORMAL = "NORMAL", "Normale"
        HIGH = "HIGH", "Rapide"
        URGENT = "URGENT", "Urgente"

    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="service_requests")
    title = models.CharField("titre", max_length=120)
    description = models.TextField("description", max_length=5000)
    category = models.ForeignKey(ProfessionCategory, on_delete=models.PROTECT, related_name="+")
    profession = models.ForeignKey(Profession, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    specialty = models.ForeignKey(
        ProfessionSpecialty, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    location_text = models.CharField("quartier ou village (saisie libre)", max_length=120, blank=True)
    address_details = models.CharField("adresse précise (privée)", max_length=255, blank=True)
    budget_min = models.PositiveIntegerField("budget minimum (FCFA)", null=True, blank=True)
    budget_max = models.PositiveIntegerField("budget maximum (FCFA)", null=True, blank=True)
    desired_date = models.DateField("date souhaitée", null=True, blank=True)
    urgency = models.CharField("urgence", max_length=8, choices=Urgency.choices, default=Urgency.NORMAL)
    status = models.CharField("statut", max_length=18, choices=Status.choices, default=Status.DRAFT)

    published_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    selected_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField("motif d'annulation", max_length=255, blank=True)
    # Prestataire retenu et montant convenu (copiés à l'acceptation du devis).
    provider = models.ForeignKey(
        "profiles.ProfessionalProfile", on_delete=models.PROTECT, null=True, blank=True, related_name="jobs"
    )
    agreed_amount = models.PositiveIntegerField("montant convenu (FCFA)", null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    review_reminder_sent_at = models.DateTimeField(null=True, blank=True)
    moderation_note = models.CharField("note de modération", max_length=255, blank=True)

    class Meta:
        verbose_name = "demande de service"
        verbose_name_plural = "demandes de services"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["client", "status"]),
            models.Index(fields=["category", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(budget_min__isnull=True) | Q(budget_max__isnull=True) | Q(budget_min__lte=F("budget_max")),
                name="services_budget_min_lte_max",
            ),
            # Un prestataire n'existe qu'à partir de la sélection.
            models.CheckConstraint(
                condition=Q(provider__isnull=True)
                | Q(status__in=["PROVIDER_SELECTED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]),
                name="services_provider_after_selection",
            ),
        ]

    def __str__(self) -> str:
        return self.title


class ServiceRequestAttachment(UUIDPrimaryKeyModel):
    """Photo ou document d'une demande. Stockage privé : accès par l'API après contrôle des droits."""

    request = models.ForeignKey(ServiceRequest, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(storage=private_storage, upload_to="requests/")
    kind = models.CharField(max_length=10, choices=[("image", "Image"), ("document", "Document")])
    original_name = models.CharField(max_length=120)
    content_type = models.CharField(max_length=60)
    size_bytes = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "pièce jointe de demande"
        verbose_name_plural = "pièces jointes de demandes"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.original_name


class ServiceRequestEvent(models.Model):
    """Historique des changements de statut et des modifications importantes (ajout seul)."""

    class Event(models.TextChoices):
        CREATED = "CREATED", "Demande créée"
        UPDATED = "UPDATED", "Demande modifiée"
        PUBLISHED = "PUBLISHED", "Demande publiée"
        PROVIDER_SELECTED = "PROVIDER_SELECTED", "Prestataire sélectionné"
        STARTED = "STARTED", "Prestation démarrée"
        COMPLETED = "COMPLETED", "Prestation terminée"
        CANCELLED = "CANCELLED", "Demande annulée"
        EXPIRED = "EXPIRED", "Demande expirée"
        MODERATED = "MODERATED", "Retirée par la modération"

    request = models.ForeignKey(ServiceRequest, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    event = models.CharField(max_length=20, choices=Event.choices)
    from_status = models.CharField(max_length=18, blank=True)
    to_status = models.CharField(max_length=18, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "événement de demande"
        verbose_name_plural = "historique des demandes"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.get_event_display()} ({self.request_id})"
