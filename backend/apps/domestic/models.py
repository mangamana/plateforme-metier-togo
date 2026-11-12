"""
Aide à domicile (phase 9) : annuaire des personnes et agences qui proposent des services de domestique
(ménage, cuisine, garde d'enfants, soin aux personnes âgées, jardinage, gardiennage, chauffeur…).

Contact : la personne choisit le numéro à afficher et **consent explicitement** à sa publication. Pour limiter la
collecte automatique, le numéro n'est montré qu'aux membres connectés dont le téléphone est vérifié. La fiche peut
être mise en pause ou retirée (suppression des données) à tout moment. La plateforme ne vérifie pas les
références : l'interface rappelle de vérifier avant d'engager et de ne jamais payer à l'avance.
"""

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location

SERVICES = [
    ("HOUSEKEEPING", "Ménage et entretien"),
    ("COOKING", "Cuisine"),
    ("LAUNDRY", "Lessive et repassage"),
    ("CHILDCARE", "Garde d'enfants"),
    ("ELDERLY_CARE", "Soin aux personnes âgées"),
    ("GARDENING", "Jardinage"),
    ("SECURITY", "Gardiennage"),
    ("DRIVER", "Chauffeur"),
    ("OTHER", "Autre service à domicile"),
]


class DomesticOffer(UUIDPrimaryKeyModel, TimeStampedModel):
    class ProviderType(models.TextChoices):
        PERSON = "PERSON", "Personne"
        AGENCY = "AGENCY", "Agence ou bureau de placement"

    class Availability(models.TextChoices):
        LIVE_IN = "LIVE_IN", "Logé(e) chez l'employeur"
        DAILY = "DAILY", "Tous les jours (rentre le soir)"
        PART_TIME = "PART_TIME", "Quelques jours par semaine"
        ONE_OFF = "ONE_OFF", "Travaux ponctuels"

    class PayPeriod(models.TextChoices):
        DAY = "DAY", "par jour"
        WEEK = "WEEK", "par semaine"
        MONTH = "MONTH", "par mois"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PUBLISHED = "PUBLISHED", "Publiée"
        PAUSED = "PAUSED", "En pause"
        SUSPENDED = "SUSPENDED", "Suspendue"

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="domestic_offer")
    provider_type = models.CharField("type", max_length=6, choices=ProviderType.choices, default=ProviderType.PERSON)
    display_name = models.CharField("nom affiché", max_length=100)
    services = ArrayField(models.CharField(max_length=14), size=len(SERVICES), verbose_name="services proposés")
    description = models.TextField("présentation", max_length=2000, blank=True)
    experience_years = models.PositiveSmallIntegerField("années d'expérience", default=0)
    availability = models.CharField("disponibilité", max_length=9, choices=Availability.choices)
    expected_pay = models.PositiveIntegerField("rémunération souhaitée (FCFA)", null=True, blank=True)
    pay_period = models.CharField("période", max_length=5, choices=PayPeriod.choices, blank=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    neighborhood = models.CharField("quartier", max_length=120, blank=True)
    languages = models.CharField("langues parlées", max_length=120, blank=True)
    contact_phone = models.CharField("numéro à contacter", max_length=16)
    has_whatsapp = models.BooleanField("joignable sur WhatsApp", default=False)
    phone_consent_at = models.DateTimeField("consentement à la publication du numéro", null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    status_note = models.CharField(max_length=255, blank=True)
    suspended_by_admin = models.BooleanField(default=False)

    class Meta:
        verbose_name = "fiche d'aide à domicile"
        verbose_name_plural = "fiches d'aide à domicile"
        ordering = ["-created_at"]
        constraints = [
            # Une fiche publiée ou en pause a obligatoirement le consentement de publier le numéro.
            models.CheckConstraint(
                condition=Q(status__in=["DRAFT", "SUSPENDED"]) | Q(phone_consent_at__isnull=False),
                name="domestic_published_has_consent",
            ),
            models.CheckConstraint(
                condition=Q(expected_pay__isnull=True) | ~Q(pay_period=""), name="domestic_pay_has_period"
            ),
        ]
        indexes = [models.Index(fields=["status", "availability"])]

    def __str__(self) -> str:
        return self.display_name
