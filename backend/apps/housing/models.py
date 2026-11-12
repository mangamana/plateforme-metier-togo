"""
Logements (phase 9) : les bailleurs et propriétaires publient des maisons, appartements, chambres, terrains ou
boutiques à louer ou à vendre ; les clients intéressés demandent une visite.

Confidentialité : l'adresse précise n'est communiquée qu'à la personne dont la visite est acceptée. Le prix est
indicatif : la plateforme met en relation, aucun paiement ni loyer ne transite par elle.

    BROUILLON ──publier──▶ PUBLIÉE ⇄ SUSPENDUE (modération)
                              └──▶ CLÔTURÉE (louée, vendue ou retirée)
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location


class Property(UUIDPrimaryKeyModel, TimeStampedModel):
    class Offer(models.TextChoices):
        RENT = "RENT", "À louer"
        SALE = "SALE", "À vendre"

    class PropertyType(models.TextChoices):
        HOUSE = "HOUSE", "Maison"
        APARTMENT = "APARTMENT", "Appartement"
        STUDIO = "STUDIO", "Studio"
        ROOM = "ROOM", "Chambre"
        SHOP = "SHOP", "Boutique ou local"
        LAND = "LAND", "Terrain"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PUBLISHED = "PUBLISHED", "Publiée"
        SUSPENDED = "SUSPENDED", "Suspendue"
        CLOSED = "CLOSED", "Clôturée"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="properties")
    offer = models.CharField("offre", max_length=4, choices=Offer.choices)
    property_type = models.CharField("type de bien", max_length=10, choices=PropertyType.choices)
    title = models.CharField("titre", max_length=140)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField("description", max_length=4000)
    price = models.PositiveIntegerField("prix indicatif (FCFA)", help_text="Loyer mensuel ou prix de vente.")
    deposit_months = models.PositiveSmallIntegerField("mois de caution", default=0)
    bedrooms = models.PositiveSmallIntegerField("chambres", default=0)
    bathrooms = models.PositiveSmallIntegerField("salles d'eau", default=0)
    surface_m2 = models.PositiveIntegerField("surface (m²)", null=True, blank=True)
    furnished = models.BooleanField("meublé", default=False)
    has_water = models.BooleanField("eau courante", default=True)
    has_electricity = models.BooleanField("électricité", default=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    neighborhood = models.CharField("quartier", max_length=120, blank=True)
    address_details = models.CharField(
        "adresse précise (privée)", max_length=200, blank=True, help_text="Communiquée seulement après acceptation."
    )
    available_from = models.DateField("disponible à partir du", null=True, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    status_note = models.CharField(max_length=255, blank=True)
    suspended_by_admin = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "logement"
        verbose_name_plural = "logements"
        ordering = ["-published_at", "-created_at"]
        constraints = [
            # Un terrain n'a ni chambre ni salle d'eau.
            models.CheckConstraint(
                condition=~Q(property_type="LAND") | Q(bedrooms=0, bathrooms=0), name="property_land_without_rooms"
            ),
        ]
        indexes = [models.Index(fields=["status", "offer", "property_type"])]

    def __str__(self) -> str:
        return self.title


class PropertyPhoto(UUIDPrimaryKeyModel, TimeStampedModel):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("photo", upload_to="housing/", blank=True)
    thumbnail = models.ImageField(upload_to="housing/", blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "photo de logement"
        verbose_name_plural = "photos de logement"
        ordering = ["position", "created_at"]


class VisitRequest(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        DECLINED = "DECLINED", "Refusée"
        CANCELLED = "CANCELLED", "Annulée"

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="visits")
    visitor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="property_visits")
    scheduled_at = models.DateTimeField("date et heure souhaitées")
    message = models.CharField("message", max_length=500, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING, db_index=True)
    owner_note = models.CharField("réponse du propriétaire", max_length=300, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "demande de visite"
        verbose_name_plural = "demandes de visite"
        ordering = ["scheduled_at"]
        constraints = [
            # Un visiteur n'a qu'une demande en attente ou acceptée à la fois pour un même logement.
            models.UniqueConstraint(
                fields=["property", "visitor"],
                condition=Q(status__in=["PENDING", "ACCEPTED"]),
                name="visit_one_active_per_visitor",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.property_id} {self.scheduled_at:%d/%m/%Y %H:%M}"
