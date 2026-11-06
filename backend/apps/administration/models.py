from django.conf import settings
from django.db import models
from django.db.models import Q


class AuditLog(models.Model):
    """
    Journal des actions sensibles d'administration (ajout seul).

    Les modifications des référentiels faites dans l'admin Django sont en plus
    tracées par l'historique natif de Django (LogEntry).
    """

    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    action = models.CharField("action", max_length=64)
    target_type = models.CharField("type de cible", max_length=64)
    target_id = models.CharField("identifiant de la cible", max_length=64)
    target_label = models.CharField("cible", max_length=255, blank=True)
    details = models.JSONField("détails", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    created_at = models.DateTimeField("date", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "action d'administration"
        verbose_name_plural = "journal d'audit"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["target_type", "target_id"]), models.Index(fields=["action", "created_at"])]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.target_label}"


# --------------------------------------------------------------------------
# Phase 7 : paramètres, vérifications, signalements génériques
# --------------------------------------------------------------------------
from django.core.files.storage import storages  # noqa: E402

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel  # noqa: E402


def private_storage():
    return storages["private"]


class PlatformSetting(models.Model):
    """
    Paramètres NON sensibles de la plateforme (un seul enregistrement). Aucune clé secrète ni variable d'environnement
    n'est stockée ici. `require_*_approval` à `None` signifie « suivre la valeur de l'environnement ».
    """

    platform_name = models.CharField("nom de la plateforme", max_length=80, default="Artimets")
    contact_email = models.EmailField("e-mail de contact", blank=True)
    contact_phone = models.CharField("téléphone de contact", max_length=30, blank=True)
    public_message = models.CharField("message d'information (bandeau)", max_length=300, blank=True)
    maintenance_mode = models.BooleanField("mode maintenance", default=False)
    maintenance_message = models.CharField("message de maintenance", max_length=300, blank=True)
    require_training_approval = models.BooleanField("validation des formations", null=True, blank=True)
    require_job_approval = models.BooleanField("validation des offres et missions", null=True, blank=True)
    logo = models.ImageField("logo", upload_to="platform/", blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "paramètres de la plateforme"
        verbose_name_plural = "paramètres de la plateforme"

    def __str__(self) -> str:
        return "Paramètres de la plateforme"

    def save(self, *args, **kwargs):
        self.pk = 1  # singleton
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "PlatformSetting":
        setting, _ = cls.objects.get_or_create(pk=1)
        return setting


class VerificationRequest(UUIDPrimaryKeyModel, TimeStampedModel):
    class Kind(models.TextChoices):
        IDENTITY = "IDENTITY", "Identité"
        ACTIVITY = "ACTIVITY", "Activité professionnelle"
        QUALIFICATION = "QUALIFICATION", "Qualification ou diplôme"
        ORGANIZATION = "ORGANIZATION", "Organisation"

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        IN_REVIEW = "IN_REVIEW", "En cours d'examen"
        INFO_REQUESTED = "INFO_REQUESTED", "Informations complémentaires demandées"
        VALIDATED = "VALIDATED", "Validé"
        REJECTED = "REJECTED", "Refusé"
        SUSPENDED = "SUSPENDED", "Suspendu"

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="verification_requests"
    )
    kind = models.CharField("type", max_length=14, choices=Kind.choices)
    organization = models.ForeignKey(
        "organizations.OrganizationProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verification_requests",
    )
    qualification = models.ForeignKey(
        "profiles.ProfessionalQualification",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verification_requests",
    )
    target_key = models.CharField(max_length=60, editable=False)
    status = models.CharField("statut", max_length=14, choices=Status.choices, default=Status.PENDING)
    message = models.TextField("message du demandeur", max_length=1000, blank=True)
    requested_info = models.TextField("informations demandées", max_length=1000, blank=True)
    decision_note = models.CharField("motif de la décision", max_length=500, blank=True)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "demande de vérification"
        verbose_name_plural = "demandes de vérification"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["applicant", "target_key"],
                condition=Q(status__in=["PENDING", "IN_REVIEW", "INFO_REQUESTED", "VALIDATED"]),
                name="verification_one_active_per_target",
            )
        ]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} — {self.applicant} ({self.get_status_display()})"


class VerificationDocument(UUIDPrimaryKeyModel):
    """Justificatif d'un dossier : stockage privé, jamais d'URL publique."""

    request = models.ForeignKey(VerificationRequest, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(storage=private_storage, upload_to="verifications/")
    label = models.CharField(max_length=80, blank=True)
    original_name = models.CharField(max_length=120)
    content_type = models.CharField(max_length=60)
    size_bytes = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.original_name


class VerificationEvent(models.Model):
    """Historique d'un dossier (ajout seul)."""

    class Action(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Dossier déposé"
        DOCUMENT_ADDED = "DOCUMENT_ADDED", "Document ajouté"
        INFO_PROVIDED = "INFO_PROVIDED", "Informations fournies"
        REVIEW_STARTED = "REVIEW_STARTED", "Examen commencé"
        INFO_REQUESTED = "INFO_REQUESTED", "Informations demandées"
        VALIDATED = "VALIDATED", "Validé"
        REJECTED = "REJECTED", "Refusé"
        SUSPENDED = "SUSPENDED", "Suspendu"

    request = models.ForeignKey(VerificationRequest, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.get_action_display()} ({self.created_at:%d/%m/%Y})"


class ContentReport(TimeStampedModel):
    """Signalement générique (offres, demandes, organisations, réalisations) ; les autres modules ont leurs tables."""

    class Category(models.TextChoices):
        SCAM = "SCAM", "Tentative d'escroquerie"
        FALSE_CONTENT = "FALSE_CONTENT", "Fausse offre ou contenu mensonger"
        FAKE_ORG = "FAKE_ORG", "Faux centre ou faux recruteur"
        ABUSE = "ABUSE", "Comportement abusif"
        INAPPROPRIATE = "INAPPROPRIATE", "Contenu inapproprié"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "À traiter"
        IN_REVIEW = "IN_REVIEW", "En cours d'examen"
        RESOLVED = "RESOLVED", "Traité"
        DISMISSED = "DISMISSED", "Classé sans suite"

    class Priority(models.TextChoices):
        LOW = "LOW", "Basse"
        NORMAL = "NORMAL", "Normale"
        HIGH = "HIGH", "Haute"
        URGENT = "URGENT", "Urgente"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="content_reports")
    target_type = models.CharField(max_length=24)
    target_id = models.CharField(max_length=64)
    target_label = models.CharField(max_length=200, blank=True)
    category = models.CharField("catégorie", max_length=14, choices=Category.choices)
    description = models.TextField("description", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    priority = models.CharField("priorité", max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    decision = models.CharField("décision", max_length=255, blank=True)
    internal_comment = models.TextField("commentaire interne", max_length=1000, blank=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "signalement de contenu"
        verbose_name_plural = "signalements de contenus"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "target_type", "target_id"],
                condition=Q(status__in=["OPEN", "IN_REVIEW"]),
                name="content_one_open_report_per_reporter",
            )
        ]
        indexes = [models.Index(fields=["target_type", "target_id"]), models.Index(fields=["status", "priority"])]

    def __str__(self) -> str:
        return f"{self.get_category_display()} — {self.target_label}"
