"""
Abonnements et paiements (phase 8).

Le modèle est indépendant du prestataire de paiement : une transaction est créée « en attente » par le serveur, puis
réglée uniquement par une confirmation serveur-à-serveur dont la signature est vérifiée (ou, en environnement de
test explicitement activé, par la confirmation de test marquée `is_test`). Aucun numéro de carte, code PIN ou mot de
passe de paiement n'est reçu ni stocké par la plateforme.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel


class Plan(TimeStampedModel):
    code = models.SlugField("code", max_length=40, unique=True)
    name = models.CharField("nom", max_length=80)
    description = models.CharField("description", max_length=400, blank=True)
    features = models.TextField("avantages (un par ligne)", max_length=1500, blank=True)
    price = models.PositiveIntegerField("prix (FCFA)", default=0, help_text="0 = offre gratuite.")
    duration_days = models.PositiveSmallIntegerField("durée (jours)", default=30)
    audience = models.CharField(
        "public visé", max_length=20, blank=True, help_text="Libre : professionnel, recruteur, centre…"
    )
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField("proposé à l'inscription", default=True)

    class Meta:
        verbose_name = "formule d'abonnement"
        verbose_name_plural = "formules d'abonnement"
        ordering = ["display_order", "price"]

    def __str__(self) -> str:
        return self.name


class Subscription(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        EXPIRED = "EXPIRED", "Expirée"
        CANCELLED = "CANCELLED", "Résiliée"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    auto_renew = models.BooleanField("renouvellement à l'échéance", default=False)
    is_test = models.BooleanField("abonnement de test", default=False)
    reminded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"
        ordering = ["-ends_at"]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="subscription_dates_ordered"),
            models.UniqueConstraint(
                fields=["user"], condition=Q(status="ACTIVE"), name="subscription_one_active_per_user"
            ),
        ]


class Transaction(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SUCCEEDED = "SUCCEEDED", "Réussie"
        FAILED = "FAILED", "Échouée"
        CANCELLED = "CANCELLED", "Annulée"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transactions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="transactions")
    amount = models.PositiveIntegerField("montant (FCFA)")
    currency = models.CharField(max_length=3, default="XOF")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    provider = models.CharField("prestataire", max_length=30)
    reference = models.CharField("référence interne", max_length=40, unique=True)
    provider_reference = models.CharField("référence du prestataire", max_length=120, blank=True)
    idempotency_key = models.CharField(max_length=80)
    is_test = models.BooleanField("transaction de test (aucun argent réel)", default=False)
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name="transactions"
    )
    settled_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "transaction"
        verbose_name_plural = "transactions"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "idempotency_key"], name="transaction_idempotency_per_user"),
        ]


class ProviderEvent(models.Model):
    """Événement de prestataire déjà traité : garantit qu'une notification rejouée n'agit qu'une fois."""

    provider = models.CharField(max_length=30)
    event_id = models.CharField(max_length=120)
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name="events")
    outcome = models.CharField(max_length=20)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "event_id"], name="provider_event_once")]

    def __str__(self) -> str:
        return f"{self.provider}:{self.event_id}"
