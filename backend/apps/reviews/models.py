"""
Avis des clients sur les prestations terminées.

Garanties : un seul avis par demande (OneToOne) ; l'auteur est forcément le client de la
demande et le professionnel est forcément le prestataire retenu (copiés par le service, jamais
saisis par l'utilisateur) ; les notes sont des entiers de 1 à 5 (contraintes en base).
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.profiles.models import ProfessionalProfile
from apps.services.models import ServiceRequest

RATING = [MinValueValidator(1), MaxValueValidator(5)]
RATING_FIELDS = (
    "rating_overall",
    "rating_quality",
    "rating_timeliness",
    "rating_communication",
    "rating_professionalism",
)


class Review(UUIDPrimaryKeyModel, TimeStampedModel):
    class Status(models.TextChoices):
        PUBLISHED = "PUBLISHED", "Publié"
        HIDDEN = "HIDDEN", "Masqué par la modération"

    request = models.OneToOneField(ServiceRequest, on_delete=models.PROTECT, related_name="review")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reviews_written")
    professional = models.ForeignKey(ProfessionalProfile, on_delete=models.PROTECT, related_name="reviews")
    rating_overall = models.PositiveSmallIntegerField("note générale", validators=RATING)
    rating_quality = models.PositiveSmallIntegerField("qualité du travail", validators=RATING)
    rating_timeliness = models.PositiveSmallIntegerField("respect des délais", validators=RATING)
    rating_communication = models.PositiveSmallIntegerField("communication", validators=RATING)
    rating_professionalism = models.PositiveSmallIntegerField("professionnalisme", validators=RATING)
    comment = models.TextField("commentaire", max_length=1500, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PUBLISHED)
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    moderated_at = models.DateTimeField(null=True, blank=True)
    moderation_reason = models.CharField("motif de modération", max_length=255, blank=True)
    reply = models.TextField("réponse du professionnel", max_length=1000, blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "avis"
        verbose_name_plural = "avis"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["professional", "status", "-created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(rating_overall__gte=1, rating_overall__lte=5)
                & Q(rating_quality__gte=1, rating_quality__lte=5)
                & Q(rating_timeliness__gte=1, rating_timeliness__lte=5)
                & Q(rating_communication__gte=1, rating_communication__lte=5)
                & Q(rating_professionalism__gte=1, rating_professionalism__lte=5),
                name="reviews_ratings_1_to_5",
            )
        ]

    def __str__(self) -> str:
        return f"{self.rating_overall}/5 — {self.professional.slug}"


class ReviewReport(models.Model):
    class Reason(models.TextChoices):
        ABUSIVE = "ABUSIVE", "Propos injurieux ou abusifs"
        FALSE = "FALSE", "Avis mensonger ou sans prestation réelle"
        PERSONAL_DATA = "PERSONAL_DATA", "Données personnelles"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "À traiter"
        REVIEWED = "REVIEWED", "Traité"
        DISMISSED = "DISMISSED", "Classé sans suite"

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField("motif", max_length=14, choices=Reason.choices)
    details = models.TextField("précisions", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "signalement d'avis"
        verbose_name_plural = "signalements d'avis"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["review", "reporter"], condition=Q(status="OPEN"), name="reviews_one_open_report"
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_reason_display()} — {self.review_id}"
