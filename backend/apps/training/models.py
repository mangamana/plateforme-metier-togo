"""
Module Formation et apprentissage (phase 5).

Une formation est proposée soit par un formateur indépendant (rôle TRAINER), soit au nom d'un centre de
formation (organisation de type « Centre de formation »). Les apprenants postulent, le formateur décide, suit
la progression par modules et les présences, valide les compétences acquises puis délivre une attestation.

Cycle de vie d'une formation :

    BROUILLON ──publier──▶ [EN_ATTENTE_DE_VALIDATION] ──approbation──▶ PUBLIÉE ⇄ COMPLÈTE
                                                                           │ démarrer
                                                                           ▼
                                                                       EN_COURS ──▶ TERMINÉE ──▶ ARCHIVÉE
    Annulation possible avant la fin : ANNULÉE.   « Suspendre » = repasser en brouillon (retrait du catalogue).

La catégorie professionnelle réutilise `ProfessionCategory` (administrable dans Django Admin).
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.organizations.models import OrganizationProfile
from apps.professions.models import Profession, ProfessionCategory, Skill


class Training(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PENDING_REVIEW = "PENDING_REVIEW", "En attente de validation"
        PUBLISHED = "PUBLISHED", "Publiée"
        FULL = "FULL", "Complète"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        COMPLETED = "COMPLETED", "Terminée"
        CANCELLED = "CANCELLED", "Annulée"
        ARCHIVED = "ARCHIVED", "Archivée"

    class Level(models.TextChoices):
        BEGINNER = "BEGINNER", "Débutant"
        INTERMEDIATE = "INTERMEDIATE", "Intermédiaire"
        ADVANCED = "ADVANCED", "Avancé"

    class TrainingType(models.TextChoices):
        CLASSROOM = "CLASSROOM", "Formation en salle"
        WORKSHOP = "WORKSHOP", "Formation pratique en atelier"
        APPRENTICESHIP = "APPRENTICESHIP", "Apprentissage auprès d'un artisan"
        INDIVIDUAL = "INDIVIDUAL", "Formation individuelle"
        GROUP = "GROUP", "Formation en groupe"
        INTERNSHIP = "INTERNSHIP", "Stage pratique"

    class Modality(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        ONLINE = "ONLINE", "En ligne"
        HYBRID = "HYBRID", "Hybride"

    # Statuts visibles dans le catalogue public.
    PUBLIC_STATUSES = (Status.PUBLISHED, Status.FULL, Status.IN_PROGRESS)

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_trainings")
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.PROTECT, null=True, blank=True, related_name="trainings"
    )
    trainer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="trainings_led")
    title = models.CharField("titre", max_length=160)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField("description", max_length=5000)
    category = models.ForeignKey(ProfessionCategory, on_delete=models.PROTECT, related_name="trainings")
    profession = models.ForeignKey(
        Profession, on_delete=models.PROTECT, null=True, blank=True, related_name="trainings"
    )
    skills = models.ManyToManyField(Skill, blank=True, related_name="trainings", verbose_name="compétences enseignées")
    objectives = models.TextField("objectifs pédagogiques", max_length=3000, blank=True)
    level = models.CharField("niveau", max_length=14, choices=Level.choices, default=Level.BEGINNER)
    prerequisites = models.TextField("prérequis", max_length=2000, blank=True)
    duration_label = models.CharField("durée (texte libre)", max_length=60, blank=True, help_text="Ex. « 3 mois ».")
    duration_hours = models.PositiveSmallIntegerField(
        "nombre d'heures", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5000)]
    )
    training_type = models.CharField("type", max_length=14, choices=TrainingType.choices, default=TrainingType.GROUP)
    modality = models.CharField("modalité", max_length=10, choices=Modality.choices, default=Modality.IN_PERSON)
    price = models.PositiveIntegerField("prix (FCFA)", default=0, help_text="0 = formation gratuite.")
    capacity = models.PositiveSmallIntegerField("places", default=0, validators=[MaxValueValidator(5000)])
    registration_deadline = models.DateField("date limite d'inscription", null=True, blank=True)
    start_date = models.DateField("date de début", null=True, blank=True)
    end_date = models.DateField("date de fin", null=True, blank=True)
    program = models.TextField("programme détaillé", max_length=8000, blank=True)
    address = models.CharField("adresse ou lieu", max_length=255, blank=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    locality_details = models.CharField("quartier ou village (saisie libre)", max_length=120, blank=True)
    cover_image = models.ImageField("image de présentation", upload_to="trainings/covers/", blank=True)
    conditions = models.TextField("conditions d'inscription", max_length=2000, blank=True)
    status = models.CharField("statut", max_length=14, choices=Status.choices, default=Status.DRAFT)
    status_note = models.CharField("motif (annulation, refus de validation)", max_length=255, blank=True)
    published_at = models.DateTimeField("publiée le", null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    suspended_by_admin = models.BooleanField("suspendue par l'administration", default=False)

    class Meta:
        verbose_name = "formation"
        verbose_name_plural = "formations"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "start_date"]), models.Index(fields=["category", "status"])]

    def __str__(self) -> str:
        return self.title

    @property
    def is_free(self) -> bool:
        return self.price == 0

    @property
    def provider_name(self) -> str:
        return self.organization.organization_name if self.organization_id else trainer_public_name(self.trainer)


def trainer_public_name(user) -> str:
    """Prénom + initiale du nom : le nom complet n'est jamais exposé publiquement."""
    first = user.first_name or user.display_name or "Formateur"
    return f"{first} {user.last_name[0]}." if user.last_name else first


class TrainingImage(UUIDPrimaryKeyModel):
    """Photo supplémentaire de présentation (galerie publique, ré-encodée et nettoyée)."""

    training = models.ForeignKey(Training, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("image", upload_to="trainings/gallery/")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]


class TrainingModule(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon (non visible des apprenants)"
        AVAILABLE = "AVAILABLE", "Disponible"

    training = models.ForeignKey(Training, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField("titre", max_length=160)
    description = models.TextField("description", max_length=3000, blank=True)
    objectives = models.TextField("objectifs", max_length=2000, blank=True)
    position = models.PositiveSmallIntegerField("ordre", default=0)
    estimated_minutes = models.PositiveSmallIntegerField("durée estimée (minutes)", null=True, blank=True)
    resources = models.TextField("ressources (liens, documents à prévoir)", max_length=2000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        verbose_name = "module"
        ordering = ["position", "created_at"]

    def __str__(self) -> str:
        return f"{self.position}. {self.title}"


class TrainingSession(UUIDPrimaryKeyModel):
    """Séance datée (présences des formations présentielles)."""

    training = models.ForeignKey(Training, on_delete=models.CASCADE, related_name="sessions")
    date = models.DateField("date")
    start_time = models.TimeField("début", null=True, blank=True)
    end_time = models.TimeField("fin", null=True, blank=True)
    title = models.CharField("intitulé", max_length=120, blank=True)

    class Meta:
        verbose_name = "séance"
        ordering = ["date", "start_time"]


class TrainingApplication(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        UNDER_REVIEW = "UNDER_REVIEW", "En cours d'examen"
        ACCEPTED = "ACCEPTED", "Acceptée"
        REJECTED = "REJECTED", "Refusée"
        WAITLISTED = "WAITLISTED", "Liste d'attente"
        CANCELLED = "CANCELLED", "Annulée par l'apprenant"

    training = models.ForeignKey(Training, on_delete=models.PROTECT, related_name="applications")
    learner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="training_applications"
    )
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.PENDING)
    motivation = models.TextField("motivation", max_length=2000)
    experience = models.TextField("expérience dans le domaine", max_length=1500, blank=True)
    availability_note = models.CharField("disponibilités", max_length=255, blank=True)
    decision_note = models.CharField("message du formateur à l'apprenant", max_length=255, blank=True)
    trainer_remarks = models.TextField("remarques pédagogiques", max_length=2000, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    completed_at = models.DateTimeField("fin de formation validée le", null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "candidature"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["training", "learner"], name="training_one_application_per_learner")
        ]
        indexes = [models.Index(fields=["training", "status"])]

    def __str__(self) -> str:
        return f"{self.learner} → {self.training} ({self.get_status_display()})"


class ModuleProgress(models.Model):
    """Module terminé par un apprenant (la progression est calculée à partir de ces lignes)."""

    application = models.ForeignKey(TrainingApplication, on_delete=models.CASCADE, related_name="module_progress")
    module = models.ForeignKey(TrainingModule, on_delete=models.CASCADE, related_name="progress")
    completed_at = models.DateTimeField(auto_now_add=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    note = models.CharField("remarque", max_length=255, blank=True)

    class Meta:
        verbose_name = "progression d'un module"
        constraints = [
            models.UniqueConstraint(fields=["application", "module"], name="training_one_progress_per_module")
        ]

    def __str__(self) -> str:
        return f"{self.module} — {self.application_id}"


class TrainingAttendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Présent"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "En retard"
        EXCUSED = "EXCUSED", "Absence excusée"

    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="attendance")
    application = models.ForeignKey(TrainingApplication, on_delete=models.CASCADE, related_name="attendance")
    status = models.CharField("présence", max_length=8, choices=Status.choices)
    note = models.CharField("remarque", max_length=255, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "présence"
        constraints = [models.UniqueConstraint(fields=["session", "application"], name="training_one_attendance")]

    def __str__(self) -> str:
        return f"{self.session_id} — {self.get_status_display()}"


class AcquiredSkill(models.Model):
    """Compétence validée par le formateur à l'issue d'une formation (n'écrase jamais les compétences déclarées)."""

    class Level(models.TextChoices):
        BEGINNER = "BEGINNER", "Débutant"
        INTERMEDIATE = "INTERMEDIATE", "Intermédiaire"
        ADVANCED = "ADVANCED", "Avancé"

    application = models.ForeignKey(TrainingApplication, on_delete=models.CASCADE, related_name="acquired_skills")
    learner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="acquired_skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, related_name="acquisitions")
    training = models.ForeignKey(Training, on_delete=models.PROTECT, related_name="acquired_skills")
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    level = models.CharField("niveau atteint", max_length=12, choices=Level.choices, blank=True)
    acquired_at = models.DateField("date d'acquisition")
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    is_public = models.BooleanField("visible sur mon profil public", default=False)

    class Meta:
        verbose_name = "compétence acquise"
        verbose_name_plural = "compétences acquises"
        ordering = ["-acquired_at", "skill__name"]
        constraints = [
            models.UniqueConstraint(fields=["application", "skill"], name="training_one_skill_per_application")
        ]

    def __str__(self) -> str:
        return f"{self.skill} — {self.learner}"


class TrainingCertificate(UUIDPrimaryKeyModel):
    """
    Attestation de formation Artimets. Les données sont figées à la délivrance (`snapshot`) : elles ne
    changent plus si la formation est modifiée ensuite. Ce n'est PAS un diplôme ni une certification d'État.
    """

    application = models.OneToOneField(TrainingApplication, on_delete=models.PROTECT, related_name="certificate")
    code = models.CharField("identifiant", max_length=24, unique=True, editable=False)
    issued_at = models.DateTimeField("délivrée le", auto_now_add=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    snapshot = models.JSONField("contenu figé", default=dict)
    revoked_at = models.DateTimeField("révoquée le", null=True, blank=True)
    revoked_reason = models.CharField("motif de révocation", max_length=255, blank=True)

    class Meta:
        verbose_name = "attestation"
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.code

    @property
    def is_valid(self) -> bool:
        return self.revoked_at is None


class TrainingReport(TimeStampedModel):
    class Reason(models.TextChoices):
        MISLEADING = "MISLEADING", "Annonce trompeuse"
        FRAUD = "FRAUD", "Tentative d'arnaque"
        INAPPROPRIATE = "INAPPROPRIATE", "Contenu inapproprié"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "À traiter"
        REVIEWED = "REVIEWED", "Traité"
        DISMISSED = "DISMISSED", "Sans suite"

    training = models.ForeignKey(Training, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField("motif", max_length=14, choices=Reason.choices)
    details = models.TextField("précisions", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "signalement de formation"
        verbose_name_plural = "signalements de formations"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["training", "reporter"], condition=Q(status="OPEN"), name="training_one_open_report"
            )
        ]
