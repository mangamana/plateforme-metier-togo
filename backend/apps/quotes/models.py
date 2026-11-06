"""
Propositions (devis) des professionnels en réponse à une demande de service.

Règles garanties par la base de données :
- un professionnel n'a qu'une proposition ACTIVE (en attente ou acceptée) par demande ;
- une demande n'a qu'UNE proposition acceptée.
Aucun paiement : le montant est un devis estimatif en FCFA.
"""

from django.core.files.storage import storages
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.profiles.models import ProfessionalProfile
from apps.services.models import ServiceRequest


def private_storage():
    return storages["private"]


class Proposal(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        REJECTED = "REJECTED", "Refusée"
        WITHDRAWN = "WITHDRAWN", "Retirée"
        EXPIRED = "EXPIRED", "Expirée"

    request = models.ForeignKey(ServiceRequest, on_delete=models.CASCADE, related_name="proposals")
    professional = models.ForeignKey(ProfessionalProfile, on_delete=models.PROTECT, related_name="proposals")
    description = models.TextField("solution proposée", max_length=3000)
    amount = models.PositiveIntegerField("montant estimé (FCFA)", validators=[MinValueValidator(1)])
    delay_days = models.PositiveSmallIntegerField(
        "délai d'exécution (jours)", validators=[MinValueValidator(1), MaxValueValidator(730)]
    )
    available_from = models.DateField("disponible à partir du", null=True, blank=True)
    conditions = models.TextField("conditions particulières", max_length=1500, blank=True)
    valid_until = models.DateField("valable jusqu'au", null=True, blank=True)
    attachment = models.FileField("pièce jointe (privée)", storage=private_storage, upload_to="proposals/", blank=True)
    attachment_name = models.CharField(max_length=120, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField("motif", max_length=255, blank=True)

    class Meta:
        verbose_name = "proposition"
        verbose_name_plural = "propositions"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["request", "status"]), models.Index(fields=["professional", "status"])]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "professional"],
                condition=Q(status__in=["PENDING", "ACCEPTED"]),
                name="quotes_one_active_proposal_per_pro",
            ),
            models.UniqueConstraint(
                fields=["request"], condition=Q(status="ACCEPTED"), name="quotes_one_accepted_per_request"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.professional.slug} → {self.request.title} ({self.amount} FCFA)"
