from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify


class LocationType(models.TextChoices):
    COUNTRY = "COUNTRY", "Pays"
    REGION = "REGION", "Région"
    PREFECTURE = "PREFECTURE", "Préfecture"
    COMMUNE = "COMMUNE", "Commune"
    CANTON = "CANTON", "Canton"
    DISTRICT = "DISTRICT", "Arrondissement"
    QUARTER = "QUARTER", "Quartier"
    VILLAGE = "VILLAGE", "Village"


# Types de parent autorisés pour chaque type de localité.
ALLOWED_PARENTS: dict[str, set[str]] = {
    LocationType.COUNTRY: set(),
    LocationType.REGION: {LocationType.COUNTRY},
    LocationType.PREFECTURE: {LocationType.REGION},
    LocationType.COMMUNE: {LocationType.PREFECTURE},
    LocationType.CANTON: {LocationType.PREFECTURE, LocationType.COMMUNE},
    LocationType.DISTRICT: {LocationType.COMMUNE},
    LocationType.QUARTER: {LocationType.COMMUNE, LocationType.CANTON, LocationType.DISTRICT},
    LocationType.VILLAGE: {LocationType.COMMUNE, LocationType.CANTON, LocationType.PREFECTURE},
}


class Location(models.Model):
    """
    Localité administrative, organisée en arbre (parent → enfants).

    Aucune donnée n'est inventée : chaque localité indique sa source. Les coordonnées
    sont facultatives et ne doivent provenir que d'une source documentée.
    """

    name = models.CharField("nom", max_length=120)
    slug = models.SlugField("identifiant", max_length=140, blank=True)
    location_type = models.CharField("type", max_length=12, choices=LocationType.choices)
    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="children", verbose_name="parent"
    )
    country_code = models.CharField("code pays (ISO 3166-1)", max_length=2, default="TG")
    code = models.CharField(
        "code officiel",
        max_length=32,
        unique=True,
        null=True,
        blank=True,
        help_text="Ex. ISO 3166-2 (TG-M) ou P-code de la source officielle.",
    )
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
    source = models.CharField("source de la donnée", max_length=255, blank=True)
    is_active = models.BooleanField("active", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "localité"
        verbose_name_plural = "localités"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["parent", "slug"], name="locations_unique_slug_per_parent"),
        ]
        indexes = [models.Index(fields=["location_type", "parent"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_location_type_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)

    def clean(self):
        allowed = ALLOWED_PARENTS.get(self.location_type, set())
        parent_type = self.parent.location_type if self.parent else None
        if not allowed and self.parent is not None:
            raise ValidationError({"parent": "Un pays n'a pas de parent."})
        if allowed and parent_type not in allowed:
            labels = ", ".join(LocationType(t).label for t in allowed)
            raise ValidationError({"parent": f"Le parent doit être de type : {labels}."})

    def ancestors(self) -> list["Location"]:
        """Ancêtres du plus proche au plus éloigné (profondeur limitée)."""
        chain, current = [], self.parent
        while current is not None and len(chain) < 8:
            chain.append(current)
            current = current.parent
        return chain

    def ancestor_of_type(self, location_type: str) -> "Location | None":
        if self.location_type == location_type:
            return self
        return next((a for a in self.ancestors() if a.location_type == location_type), None)

    def is_within(self, other: "Location") -> bool:
        return self == other or other in self.ancestors()

    @property
    def path_label(self) -> str:
        """« Bè, Golfe, Maritime » (sans le pays)."""
        parts = [self.name] + [a.name for a in self.ancestors() if a.location_type != LocationType.COUNTRY]
        return ", ".join(parts)
