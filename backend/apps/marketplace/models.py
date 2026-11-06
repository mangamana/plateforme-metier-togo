"""
Marketplace (phase 8) : annonces de vente et de location de matériel, outils et fournitures de métier.

La plateforme met en relation : aucun paiement, aucune transaction n'est simulé. Le prix est indicatif et l'accord
final se fait entre les deux personnes (messagerie). Une réservation de location n'est confirmée que lorsque le
propriétaire l'accepte ; deux réservations acceptées ne peuvent jamais se chevaucher (contrainte PostgreSQL).

    BROUILLON ──publier──▶ PUBLIÉE ⇄ SUSPENDUE (modération)
                              └──▶ CLÔTURÉE (vendue, louée ou retirée)
"""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Q, Value

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.professions.models import ProfessionCategory


class Listing(UUIDPrimaryKeyModel, TimeStampedModel):
    class Kind(models.TextChoices):
        SALE = "SALE", "Vente"
        RENTAL = "RENTAL", "Location"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PUBLISHED = "PUBLISHED", "Publiée"
        SUSPENDED = "SUSPENDED", "Suspendue"
        CLOSED = "CLOSED", "Clôturée"

    class Condition(models.TextChoices):
        NEW = "NEW", "Neuf"
        GOOD = "GOOD", "Bon état"
        USED = "USED", "Usagé"
        TO_REPAIR = "TO_REPAIR", "À réparer"

    class Period(models.TextChoices):
        DAY = "DAY", "par jour"
        WEEK = "WEEK", "par semaine"
        MONTH = "MONTH", "par mois"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="listings")
    kind = models.CharField("type", max_length=6, choices=Kind.choices)
    title = models.CharField("titre", max_length=140)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField("description", max_length=4000)
    category = models.ForeignKey(ProfessionCategory, on_delete=models.PROTECT, related_name="listings")
    price = models.PositiveIntegerField("prix indicatif (FCFA)")
    rental_period = models.CharField("période de location", max_length=5, choices=Period.choices, blank=True)
    condition = models.CharField("état", max_length=9, choices=Condition.choices, default=Condition.GOOD)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    locality_details = models.CharField("quartier ou précisions", max_length=120, blank=True)
    cover = models.ImageField("photo", upload_to="marketplace/", blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    status_note = models.CharField(max_length=255, blank=True)
    suspended_by_admin = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "annonce"
        verbose_name_plural = "annonces"
        ordering = ["-published_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind="SALE", rental_period="") | Q(kind="RENTAL") & ~Q(rental_period=""),
                name="listing_rental_has_period",
            )
        ]

    def __str__(self) -> str:
        return self.title


class Reservation(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        DECLINED = "DECLINED", "Refusée"
        CANCELLED = "CANCELLED", "Annulée"

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="reservations")
    renter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    start_date = models.DateField("du")
    end_date = models.DateField("au (inclus)")
    message = models.CharField("message", max_length=500, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING, db_index=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "réservation"
        verbose_name_plural = "réservations"
        ordering = ["start_date"]
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="reservation_dates_ordered"),
            # Jamais deux réservations acceptées qui se chevauchent pour la même annonce.
            ExclusionConstraint(
                name="reservation_no_overlap_accepted",
                expressions=[
                    (
                        Func(
                            F("start_date"),
                            F("end_date"),
                            Value("[]"),
                            function="daterange",
                            output_field=DateRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                    ("listing", RangeOperators.EQUAL),
                ],
                condition=Q(status="ACCEPTED"),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.listing_id} {self.start_date}→{self.end_date}"
