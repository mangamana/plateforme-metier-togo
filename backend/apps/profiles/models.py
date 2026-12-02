"""
Profils liés au compte utilisateur : professionnel, formateur indépendant.

Le compte (accounts.User) porte l'identité et les coordonnées privées ; un profil n'en
duplique rien et ne contient que ce qui concerne l'activité. Un même compte peut avoir
un profil professionnel ET un profil formateur.

Confidentialité : l'adresse précise, les coordonnées GPS et les documents justificatifs
ne sont JAMAIS exposés publiquement (voir serializers publics et docs/profiles.md).
"""

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.files.storage import storages
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from apps.accounts.validators import validate_e164
from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.professions.models import Profession, ProfessionSpecialty, Skill


def private_storage():
    """Stockage privé des justificatifs (aucune URL publique)."""
    return storages["private"]


class Currency(models.TextChoices):
    XOF = "XOF", "Franc CFA (XOF)"


class Language(models.Model):
    """Référentiel administrable des langues (codes ISO 639 lorsqu'ils existent)."""

    name = models.CharField("nom", max_length=60, unique=True)
    code = models.CharField("code ISO 639", max_length=8, blank=True)
    is_active = models.BooleanField("active", default=True)
    display_order = models.PositiveSmallIntegerField("ordre d'affichage", default=100)

    class Meta:
        verbose_name = "langue"
        verbose_name_plural = "langues"
        ordering = ["display_order", "name"]

    def __str__(self) -> str:
        return self.name


class ProfessionalProfile(UUIDPrimaryKeyModel, TimeStampedModel):
    class Visibility(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PUBLISHED = "PUBLISHED", "Publié"
        SUSPENDED = "SUSPENDED", "Suspendu"
        ARCHIVED = "ARCHIVED", "Archivé"

    class Availability(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Disponible"
        BUSY = "BUSY", "Occupé"
        UNAVAILABLE = "UNAVAILABLE", "Indisponible"
        BY_APPOINTMENT = "BY_APPOINTMENT", "Sur rendez-vous"
        FROM_DATE = "FROM_DATE", "Disponible à partir d'une date"
        PART_TIME = "PART_TIME", "Disponible à temps partiel"
        MISSIONS_ONLY = "MISSIONS_ONLY", "Disponible pour des missions ponctuelles"

    class PricingMode(models.TextChoices):
        HOURLY = "HOURLY", "À l'heure"
        DAILY = "DAILY", "À la journée"
        FIXED = "FIXED", "Forfait"
        ON_QUOTE = "ON_QUOTE", "Sur devis"

    class LocationPrecision(models.TextChoices):
        REGION = "REGION", "Région"
        PREFECTURE = "PREFECTURE", "Préfecture"
        COMMUNE = "COMMUNE", "Commune"
        QUARTER = "QUARTER", "Quartier ou village"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="professional_profile")
    slug = models.SlugField("adresse publique", max_length=80, unique=True)

    # Présentation
    professional_title = models.CharField("intitulé professionnel", max_length=120, blank=True)
    short_description = models.CharField("description courte", max_length=200, blank=True)
    biography = models.TextField("présentation détaillée", max_length=3000, blank=True)
    years_of_experience = models.PositiveSmallIntegerField(
        "années d'expérience (déclarées)", null=True, blank=True, validators=[MaxValueValidator(70)]
    )
    profile_photo = models.ImageField("photo de profil", upload_to="profiles/photos/", blank=True)
    profile_photo_thumbnail = models.ImageField(upload_to="profiles/photos/", blank=True)
    cover_photo = models.ImageField("photo de couverture", upload_to="profiles/covers/", blank=True)

    # Métier
    main_profession = models.ForeignKey(
        Profession, on_delete=models.PROTECT, null=True, blank=True, related_name="main_profiles"
    )
    other_professions = models.ManyToManyField(Profession, blank=True, related_name="secondary_profiles")
    specialties = models.ManyToManyField(ProfessionSpecialty, blank=True, related_name="profiles")

    # Coordonnées publiques (facultatives, distinctes des coordonnées privées du compte)
    phone_number_public = models.CharField("téléphone affiché", max_length=16, blank=True, validators=[validate_e164])
    whatsapp_number = models.CharField("numéro WhatsApp affiché", max_length=16, blank=True, validators=[validate_e164])
    email_public = models.EmailField("e-mail affiché", blank=True)
    website = models.URLField("site web", blank=True)

    # Localisation : le niveau public est choisi par le professionnel.
    region = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    prefecture = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    commune = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    quarter = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    locality_details = models.CharField("quartier ou village (saisie libre)", max_length=120, blank=True)
    address_details = models.CharField("adresse précise (privée)", max_length=255, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    public_location_precision = models.CharField(
        "précision publique de la localisation",
        max_length=12,
        choices=LocationPrecision.choices,
        default=LocationPrecision.COMMUNE,
    )
    can_travel = models.BooleanField("se déplace chez le client", default=True)
    accepts_remote_work = models.BooleanField("travaille à distance", default=False)

    # Disponibilité
    availability_status = models.CharField(
        "disponibilité", max_length=16, choices=Availability.choices, default=Availability.AVAILABLE
    )
    is_available = models.BooleanField("disponible", default=True)
    availability_message = models.CharField("message de disponibilité", max_length=200, blank=True)
    available_from = models.DateField("disponible à partir du", null=True, blank=True)
    availability_updated_at = models.DateTimeField(null=True, blank=True)

    # Tarification indicative (jamais obligatoire, aucun paiement)
    pricing_mode = models.CharField(
        "mode de tarification", max_length=10, choices=PricingMode.choices, default=PricingMode.ON_QUOTE
    )
    indicative_min_price = models.PositiveIntegerField("prix indicatif minimum", null=True, blank=True)
    indicative_max_price = models.PositiveIntegerField("prix indicatif maximum", null=True, blank=True)
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.XOF)

    # État
    profile_completion_percentage = models.PositiveSmallIntegerField("complétion (%)", default=0)
    visibility_status = models.CharField(
        "visibilité", max_length=10, choices=Visibility.choices, default=Visibility.DRAFT
    )
    published_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.CharField("motif de suspension", max_length=255, blank=True)

    class Meta:
        verbose_name = "profil professionnel"
        verbose_name_plural = "profils professionnels"
        ordering = ["-updated_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(indicative_min_price__isnull=True)
                | Q(indicative_max_price__isnull=True)
                | Q(indicative_min_price__lte=F("indicative_max_price")),
                name="profiles_price_min_lte_max",
            ),
        ]
        indexes = [models.Index(fields=["visibility_status", "main_profession"])]

    def __str__(self) -> str:
        return f"{self.public_name} — {self.professional_title or 'profil professionnel'}"

    @property
    def public_name(self) -> str:
        user = self.user
        return user.display_name or user.get_full_name() or "Professionnel"


class ProfessionalSkill(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "BEGINNER", "Débutant"
        INTERMEDIATE = "INTERMEDIATE", "Intermédiaire"
        ADVANCED = "ADVANCED", "Avancé"
        EXPERT = "EXPERT", "Expert"

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, related_name="profile_links")
    level = models.CharField("niveau déclaré", max_length=12, choices=Level.choices, default=Level.INTERMEDIATE)
    years_of_practice = models.PositiveSmallIntegerField(
        "années de pratique", null=True, blank=True, validators=[MaxValueValidator(70)]
    )
    description = models.CharField("précisions", max_length=300, blank=True)
    is_primary = models.BooleanField("compétence principale", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "compétence d'un professionnel"
        verbose_name_plural = "compétences des professionnels"
        ordering = ["-is_primary", "skill__name"]
        constraints = [models.UniqueConstraint(fields=["profile", "skill"], name="profiles_unique_skill")]

    def __str__(self) -> str:
        return f"{self.skill} ({self.get_level_display()})"


class ProfessionalExperience(models.Model):
    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="experiences")
    position = models.CharField("poste ou activité", max_length=120)
    organization = models.CharField("structure ou client", max_length=120, blank=True)
    description = models.TextField("description", max_length=1500, blank=True)
    start_date = models.DateField("début")
    end_date = models.DateField("fin", null=True, blank=True)
    is_current = models.BooleanField("en cours", default=False)
    location = models.ForeignKey(Location, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    location_text = models.CharField("lieu (saisie libre)", max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "expérience"
        verbose_name_plural = "expériences"
        ordering = ["-is_current", "-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="profiles_experience_dates",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.position} — {self.organization}".rstrip(" —")


class ProfessionalQualification(models.Model):
    """
    Formation ou qualification DÉCLARÉE. Téléverser un document ne la rend pas vérifiée :
    seul un administrateur (puis un agent de vérification, phase 7) peut changer le statut.
    """

    class VerificationStatus(models.TextChoices):
        DECLARED = "DECLARED", "Déclarée (non vérifiée)"
        PENDING = "PENDING", "Vérification en cours"
        VERIFIED = "VERIFIED", "Vérifiée"
        REJECTED = "REJECTED", "Non confirmée"

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="qualifications")
    title = models.CharField("intitulé", max_length=150)
    issuing_organization = models.CharField("organisme", max_length=150, blank=True)
    description = models.TextField("description", max_length=1000, blank=True)
    issue_date = models.DateField("date d'obtention", null=True, blank=True)
    expiry_date = models.DateField("date d'expiration", null=True, blank=True)
    document = models.FileField(
        "justificatif (privé)", storage=private_storage, upload_to="qualifications/", blank=True
    )
    document_name = models.CharField(max_length=120, blank=True)
    verification_status = models.CharField(
        "statut de vérification",
        max_length=10,
        choices=VerificationStatus.choices,
        default=VerificationStatus.DECLARED,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "qualification"
        verbose_name_plural = "qualifications"
        ordering = ["-issue_date", "title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(expiry_date__isnull=True)
                | Q(issue_date__isnull=True)
                | Q(expiry_date__gte=F("issue_date")),
                name="profiles_qualification_dates",
            ),
        ]

    def __str__(self) -> str:
        return self.title


class ProfileLanguage(models.Model):
    class Level(models.TextChoices):
        BASIC = "BASIC", "Notions"
        INTERMEDIATE = "INTERMEDIATE", "Intermédiaire"
        FLUENT = "FLUENT", "Courant"
        NATIVE = "NATIVE", "Langue maternelle"

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="languages")
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="+")
    level = models.CharField("niveau déclaré", max_length=12, choices=Level.choices, default=Level.FLUENT)

    class Meta:
        verbose_name = "langue parlée"
        verbose_name_plural = "langues parlées"
        ordering = ["language__display_order"]
        constraints = [models.UniqueConstraint(fields=["profile", "language"], name="profiles_unique_language")]

    def __str__(self) -> str:
        return f"{self.language} ({self.get_level_display()})"


class ServiceArea(models.Model):
    """Localité desservie par un professionnel (il peut en déclarer plusieurs)."""

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="service_areas")
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name="+")
    radius_km = models.PositiveSmallIntegerField(
        "rayon (km)", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(300)]
    )
    notes = models.CharField("précisions", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "zone d'intervention"
        verbose_name_plural = "zones d'intervention"
        ordering = ["location__name"]
        constraints = [models.UniqueConstraint(fields=["profile", "location"], name="profiles_unique_service_area")]

    def __str__(self) -> str:
        return str(self.location)


class ProfileReport(models.Model):
    """Signalement d'un profil public par un utilisateur connecté."""

    class Reason(models.TextChoices):
        FAKE_PROFILE = "FAKE_PROFILE", "Faux profil ou usurpation"
        FRAUD = "FRAUD", "Tentative d'arnaque"
        INAPPROPRIATE = "INAPPROPRIATE", "Contenu inapproprié"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "À traiter"
        REVIEWED = "REVIEWED", "Traité"
        DISMISSED = "DISMISSED", "Classé sans suite"

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField("motif", max_length=16, choices=Reason.choices)
    details = models.TextField("précisions", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "signalement de profil"
        verbose_name_plural = "signalements de profils"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "reporter"], condition=Q(status="OPEN"), name="profiles_unique_open_report"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_reason_display()} — {self.profile}"


class TrainerProfile(TimeStampedModel):
    """Profil de formateur indépendant (rôle TRAINER), éventuellement lié au profil professionnel."""

    class Format(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        ONLINE = "ONLINE", "En ligne"
        HYBRID = "HYBRID", "Hybride"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trainer_profile")
    professional_profile = models.OneToOneField(
        ProfessionalProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="trainer_profile"
    )
    presentation = models.TextField("présentation", max_length=3000, blank=True)
    domains_of_training = models.ManyToManyField(Profession, blank=True, related_name="+", verbose_name="domaines")
    teaching_experience = models.TextField("expérience pédagogique", max_length=1500, blank=True)
    teaching_years = models.PositiveSmallIntegerField(
        "années d'enseignement", null=True, blank=True, validators=[MaxValueValidator(60)]
    )
    training_formats = ArrayField(
        models.CharField(max_length=10, choices=Format.choices), default=list, blank=True, verbose_name="formats"
    )
    availability = models.CharField("disponibilité", max_length=200, blank=True)
    languages = models.ManyToManyField(Language, blank=True, related_name="+")
    indicative_price = models.PositiveIntegerField("tarif indicatif", null=True, blank=True)
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.XOF)

    class Meta:
        verbose_name = "profil formateur"
        verbose_name_plural = "profils formateurs"

    def __str__(self) -> str:
        return f"Formateur — {self.user}"
