"""Portfolio : réalisations d'un professionnel et leurs médias (images, vidéos)."""

from django.db import models

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.locations.models import Location
from apps.professions.models import Profession, ProfessionCategory
from apps.profiles.models import ProfessionalProfile


class PortfolioItem(UUIDPrimaryKeyModel, TimeStampedModel):
    class Visibility(models.TextChoices):
        PUBLIC = "PUBLIC", "Publique"
        PRIVATE = "PRIVATE", "Privée"

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="portfolio_items")
    title = models.CharField("titre", max_length=120)
    description = models.TextField("description", max_length=2000, blank=True)
    profession = models.ForeignKey(Profession, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    category = models.ForeignKey(ProfessionCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    completion_date = models.DateField("date de réalisation", null=True, blank=True)
    location = models.ForeignKey(Location, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    location_text = models.CharField("lieu (saisie libre)", max_length=120, blank=True)
    is_featured = models.BooleanField("mise en avant", default=False)
    visibility_status = models.CharField(
        "visibilité", max_length=8, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    sort_order = models.PositiveIntegerField("ordre", default=0)
    suspended_by_admin = models.BooleanField("masquée par la modération", default=False)
    status_note = models.CharField("motif de modération", max_length=255, blank=True)
    cover = models.ForeignKey(
        "PortfolioMedia",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="image principale",
    )

    class Meta:
        verbose_name = "réalisation"
        verbose_name_plural = "réalisations"
        ordering = ["-is_featured", "sort_order", "-created_at"]
        indexes = [models.Index(fields=["profile", "visibility_status"])]

    def __str__(self) -> str:
        return self.title


class PortfolioMedia(UUIDPrimaryKeyModel):
    class MediaType(models.TextChoices):
        IMAGE = "IMAGE", "Image"
        VIDEO = "VIDEO", "Vidéo"

    item = models.ForeignKey(PortfolioItem, on_delete=models.CASCADE, related_name="media")
    media_type = models.CharField(max_length=5, choices=MediaType.choices)
    file = models.FileField(upload_to="portfolio/")
    thumbnail = models.FileField(upload_to="portfolio/thumbnails/", blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    size_bytes = models.PositiveIntegerField(default=0)
    original_name = models.CharField("nom d'origine", max_length=120, blank=True)
    caption = models.CharField("légende", max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "média de réalisation"
        verbose_name_plural = "médias de réalisations"
        ordering = ["sort_order", "created_at"]

    def __str__(self) -> str:
        return f"{self.get_media_type_display()} — {self.original_name}"
