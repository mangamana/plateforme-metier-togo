"""
Emploi, recrutement et missions temporaires (phase 6).

Une même table `Opportunity` porte les offres d'emploi (`kind=JOB`) et les missions ponctuelles (`kind=MISSION`),
distinguées par leur type ; l'API les expose via `/jobs/` et `/missions/`.

Cycle de vie d'une offre :

    BROUILLON ──publier──▶ [EN_ATTENTE_DE_VALIDATION] ──approbation──▶ PUBLIÉE ⇄ SUSPENDUE
                                                                        │ │ │
                                                          pourvue ◀─────┘ │ └─▶ EXPIRÉE (date limite dépassée)
                                                                          └─▶ ANNULÉE ──▶ ARCHIVÉE

Confidentialité : l'adresse précise d'une mission n'est révélée qu'aux candidats acceptés.
"""

from django.conf import settings
from django.core.files.storage import storages
from django.db import models

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.organizations.models import OrganizationProfile
from apps.professions.models import Profession, ProfessionCategory, Skill


def private_storage():
    return storages["private"]


class Opportunity(UUIDPrimaryKeyModel, TimeStampedModel):
    class Kind(models.TextChoices):
        JOB = "JOB", "Offre d'emploi"
        MISSION = "MISSION", "Mission"

    class OpportunityType(models.TextChoices):
        PERMANENT = "PERMANENT", "Emploi permanent"
        FIXED_TERM = "FIXED_TERM", "Emploi à durée déterminée"
        INTERNSHIP = "INTERNSHIP", "Stage"
        APPRENTICESHIP = "APPRENTICESHIP", "Apprentissage"
        TEMPORARY_MISSION = "TEMPORARY_MISSION", "Mission temporaire"
        DAILY_MISSION = "DAILY_MISSION", "Mission à la journée"
        CASUAL = "CASUAL", "Travail occasionnel"
        ONE_OFF_SERVICE = "ONE_OFF_SERVICE", "Prestation professionnelle ponctuelle"

    class WorkMode(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        REMOTE = "REMOTE", "À distance"
        HYBRID = "HYBRID", "Hybride"
        ON_CLIENT_SITE = "ON_CLIENT_SITE", "Sur site du client"

    class Experience(models.TextChoices):
        NONE = "NONE", "Aucune expérience requise"
        JUNIOR = "JUNIOR", "Moins de 2 ans"
        INTERMEDIATE = "INTERMEDIATE", "2 à 5 ans"
        SENIOR = "SENIOR", "Plus de 5 ans"

    class Period(models.TextChoices):
        MONTH = "MONTH", "par mois"
        DAY = "DAY", "par jour"
        HOUR = "HOUR", "par heure"
        TOTAL = "TOTAL", "pour la mission (total)"
        TO_DISCUSS = "TO_DISCUSS", "à discuter"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PENDING_REVIEW = "PENDING_REVIEW", "En attente de validation"
        PUBLISHED = "PUBLISHED", "Publiée"
        SUSPENDED = "SUSPENDED", "Suspendue"
        FILLED = "FILLED", "Pourvue"
        EXPIRED = "EXPIRED", "Expirée"
        CANCELLED = "CANCELLED", "Annulée"
        ARCHIVED = "ARCHIVED", "Archivée"

    MISSION_TYPES = (
        OpportunityType.TEMPORARY_MISSION,
        OpportunityType.DAILY_MISSION,
        OpportunityType.CASUAL,
        OpportunityType.ONE_OFF_SERVICE,
    )
    TRAINEE_TYPES = (OpportunityType.INTERNSHIP, OpportunityType.APPRENTICESHIP)

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opportunities")
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.PROTECT, null=True, blank=True, related_name="opportunities"
    )
    kind = models.CharField("famille", max_length=8, choices=Kind.choices, editable=False)
    opportunity_type = models.CharField("type", max_length=18, choices=OpportunityType.choices)
    title = models.CharField("titre", max_length=160)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField("description", max_length=6000)
    category = models.ForeignKey(ProfessionCategory, on_delete=models.PROTECT, related_name="opportunities")
    profession = models.ForeignKey(
        Profession, on_delete=models.PROTECT, null=True, blank=True, related_name="opportunities"
    )
    skills = models.ManyToManyField(Skill, blank=True, related_name="opportunities", verbose_name="compétences")
    positions = models.PositiveSmallIntegerField("nombre de postes ou de personnes", default=1)
    experience = models.CharField("expérience", max_length=12, choices=Experience.choices, default=Experience.NONE)
    qualifications = models.TextField("qualifications", max_length=1500, blank=True)
    compensation_min = models.PositiveIntegerField("rémunération ou budget minimum (FCFA)", null=True, blank=True)
    compensation_max = models.PositiveIntegerField("rémunération ou budget maximum (FCFA)", null=True, blank=True)
    compensation_period = models.CharField("période", max_length=10, choices=Period.choices, default=Period.TO_DISCUSS)
    work_period = models.CharField("période de travail (horaires, rythme)", max_length=200, blank=True)
    start_date = models.DateField("date de début", null=True, blank=True)
    end_date = models.DateField("date de fin", null=True, blank=True)
    start_time = models.TimeField("heure de début", null=True, blank=True)
    end_time = models.TimeField("heure de fin", null=True, blank=True)
    estimated_duration = models.CharField("durée estimée", max_length=80, blank=True)
    application_deadline = models.DateField("date limite de candidature", null=True, blank=True)
    work_mode = models.CharField("modalité", max_length=14, choices=WorkMode.choices, default=WorkMode.IN_PERSON)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    locality_details = models.CharField("quartier ou village (saisie libre)", max_length=120, blank=True)
    address_details = models.CharField("adresse précise (privée)", max_length=255, blank=True)
    conditions = models.TextField("conditions de candidature et de réalisation", max_length=2000, blank=True)
    selection_process = models.TextField("modalités de sélection", max_length=1500, blank=True)
    is_urgent = models.BooleanField("besoin urgent", default=False)
    status = models.CharField("statut", max_length=14, choices=Status.choices, default=Status.DRAFT)
    status_note = models.CharField("motif (suspension, refus de validation, annulation)", max_length=255, blank=True)
    published_at = models.DateTimeField("publiée le", null=True, blank=True)
    suspended_by_admin = models.BooleanField("suspendue par l'administration", default=False)

    class Meta:
        verbose_name = "offre ou mission"
        verbose_name_plural = "offres et missions"
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["kind", "status", "-published_at"]),
            models.Index(fields=["status", "application_deadline"]),
        ]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        self.kind = self.Kind.MISSION if self.opportunity_type in self.MISSION_TYPES else self.Kind.JOB
        super().save(*args, **kwargs)


class JobApplication(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        SENT = "SENT", "Envoyée"
        UNDER_REVIEW = "UNDER_REVIEW", "En cours d'examen"
        SHORTLISTED = "SHORTLISTED", "Présélectionnée"
        INTERVIEW_PROPOSED = "INTERVIEW_PROPOSED", "Entretien proposé"
        ACCEPTED = "ACCEPTED", "Acceptée"
        REJECTED = "REJECTED", "Refusée"
        WITHDRAWN = "WITHDRAWN", "Retirée"

    opportunity = models.ForeignKey(Opportunity, on_delete=models.PROTECT, related_name="applications")
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="job_applications")
    status = models.CharField("statut", max_length=18, choices=Status.choices, default=Status.SENT)
    message = models.TextField("message de motivation", max_length=3000, blank=True)
    cv_file = models.FileField(storage=private_storage, upload_to="applications/", blank=True)
    cv_name = models.CharField(max_length=120, blank=True)
    cv_content_type = models.CharField(max_length=60, blank=True)
    decision_message = models.CharField("message du recruteur au candidat", max_length=500, blank=True)
    recruiter_note = models.TextField(
        "note interne du recruteur (jamais visible du candidat)", max_length=2000, blank=True
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "candidature"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["opportunity", "applicant"], name="jobs_one_application_per_pair")
        ]
        indexes = [models.Index(fields=["opportunity", "status"])]

    def __str__(self) -> str:
        return f"{self.applicant} → {self.opportunity} ({self.get_status_display()})"


class Interview(UUIDPrimaryKeyModel, TimeStampedModel):
    class Mode(models.TextChoices):
        IN_PERSON = "IN_PERSON", "En personne"
        PHONE = "PHONE", "Par téléphone"
        ONLINE = "ONLINE", "En ligne (lien fourni par le recruteur)"

    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Proposé"
        ACCEPTED = "ACCEPTED", "Accepté"
        DECLINED = "DECLINED", "Refusé"
        CHANGE_REQUESTED = "CHANGE_REQUESTED", "Modification demandée"
        CANCELLED = "CANCELLED", "Annulé"

    application = models.ForeignKey(JobApplication, on_delete=models.CASCADE, related_name="interviews")
    scheduled_at = models.DateTimeField("date et heure")
    duration_minutes = models.PositiveSmallIntegerField("durée (minutes)", null=True, blank=True)
    mode = models.CharField("modalité", max_length=10, choices=Mode.choices, default=Mode.IN_PERSON)
    location_or_link = models.CharField("lieu ou lien", max_length=255, blank=True)
    message = models.CharField("message du recruteur", max_length=500, blank=True)
    candidate_message = models.CharField("réponse du candidat", max_length=500, blank=True)
    status = models.CharField("statut", max_length=16, choices=Status.choices, default=Status.PROPOSED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "entretien"
        ordering = ["scheduled_at"]
        indexes = [models.Index(fields=["application", "status"])]

    def __str__(self) -> str:
        return f"Entretien du {self.scheduled_at:%d/%m/%Y %H:%M}"
