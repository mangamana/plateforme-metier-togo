from django.conf import settings
from django.db import models
from django.db.models import Q


class NotificationType(models.TextChoices):
    REQUEST_MATCH = "REQUEST_MATCH", "Nouvelle demande correspondant à votre métier"
    PROPOSAL_RECEIVED = "PROPOSAL_RECEIVED", "Nouvelle proposition reçue"
    PROPOSAL_ACCEPTED = "PROPOSAL_ACCEPTED", "Proposition acceptée"
    PROPOSAL_REJECTED = "PROPOSAL_REJECTED", "Proposition refusée"
    MESSAGE_RECEIVED = "MESSAGE_RECEIVED", "Nouveau message"
    REVIEW_RECEIVED = "REVIEW_RECEIVED", "Nouvelle évaluation"
    REQUEST_STATUS = "REQUEST_STATUS", "Changement de statut d'une demande"
    REMINDER = "REMINDER", "Rappel"
    TRAINING_APPLICATION = "TRAINING_APPLICATION", "Candidature à une formation"
    TRAINING_DECISION = "TRAINING_DECISION", "Décision sur une candidature"
    TRAINING_UPDATE = "TRAINING_UPDATE", "Changement d'une formation"
    TRAINING_MODULE = "TRAINING_MODULE", "Nouveau module de formation"
    TRAINING_CERTIFICATE = "TRAINING_CERTIFICATE", "Attestation de formation"
    TRAINING_REMINDER = "TRAINING_REMINDER", "Formation bientôt commencée"
    JOB_APPLICATION = "JOB_APPLICATION", "Candidature à une offre"
    JOB_STATUS = "JOB_STATUS", "Suivi d'une offre ou d'une candidature"
    JOB_INTERVIEW = "JOB_INTERVIEW", "Entretien"
    VERIFICATION = "VERIFICATION", "Vérification"
    MARKETPLACE = "MARKETPLACE", "Marketplace"
    BILLING = "BILLING", "Abonnement"
    HOUSING = "HOUSING", "Logement et aide à domicile"
    FEED = "FEED", "Publications"


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField("type", max_length=24, choices=NotificationType.choices)
    title = models.CharField("titre", max_length=160)
    body = models.CharField("texte", max_length=400, blank=True)
    target_url = models.CharField("destination (chemin interne)", max_length=200, blank=True)
    data = models.JSONField("données", default=dict, blank=True)
    collapse_key = models.CharField(
        max_length=80, blank=True, help_text="Regroupe les notifications répétitives (ex. messages d'une conversation)."
    )
    channels_sent = models.JSONField("canaux utilisés", default=list, blank=True)
    read_at = models.DateTimeField("lue le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("mise à jour le", auto_now=True)

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-updated_at", "-id"]
        indexes = [
            models.Index(fields=["user", "read_at", "-updated_at"]),
            models.Index(fields=["user", "collapse_key"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(target_url="") | Q(target_url__startswith="/"), name="notif_internal_url"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_type_display()} → {self.user_id}"


class NotificationPreference(models.Model):
    """Choix de canaux par type d'événement. Absent = valeurs par défaut (application activée seulement)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences"
    )
    type = models.CharField("type", max_length=24, choices=NotificationType.choices)
    in_app = models.BooleanField("dans l'application", default=True)
    sms = models.BooleanField("par SMS", default=False)
    email = models.BooleanField("par e-mail", default=False)

    class Meta:
        verbose_name = "préférence de notification"
        verbose_name_plural = "préférences de notification"
        constraints = [models.UniqueConstraint(fields=["user", "type"], name="notif_pref_unique")]

    def __str__(self) -> str:
        return f"{self.user_id} — {self.type}"
