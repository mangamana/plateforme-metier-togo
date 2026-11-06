"""
Référentiel administrable des métiers : catégories → métiers → spécialités, et compétences.

Aucun métier n'est codé en dur dans le frontend : tout provient de ces tables, que
l'administration peut compléter, modifier ou désactiver sans changer le code.
"""

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.text import slugify

from .normalization import normalize_label


class ReferentialModel(models.Model):
    name = models.CharField("nom", max_length=120)
    slug = models.SlugField("identifiant", max_length=140, blank=True)
    description = models.TextField("description", blank=True)
    is_active = models.BooleanField("actif", default=True)
    display_order = models.PositiveSmallIntegerField("ordre d'affichage", default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["display_order", "name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)


class ProfessionCategory(ReferentialModel):
    icon = models.CharField("icône", max_length=40, blank=True, help_text="Nom d'icône Lucide (ex. scissors).")

    class Meta(ReferentialModel.Meta):
        verbose_name = "catégorie de métiers"
        verbose_name_plural = "catégories de métiers"
        constraints = [models.UniqueConstraint(fields=["slug"], name="professions_category_unique_slug")]


class Profession(ReferentialModel):
    category = models.ForeignKey(
        ProfessionCategory, on_delete=models.PROTECT, related_name="professions", verbose_name="catégorie"
    )
    synonyms = ArrayField(
        models.CharField(max_length=80), blank=True, default=list, help_text="Autres appellations, pour la recherche."
    )

    class Meta(ReferentialModel.Meta):
        verbose_name = "métier"
        verbose_name_plural = "métiers"
        constraints = [models.UniqueConstraint(fields=["slug"], name="professions_profession_unique_slug")]
        indexes = [models.Index(fields=["category", "is_active"])]


class ProfessionSpecialty(ReferentialModel):
    profession = models.ForeignKey(
        Profession, on_delete=models.PROTECT, related_name="specialties", verbose_name="métier"
    )

    class Meta(ReferentialModel.Meta):
        verbose_name = "spécialité"
        verbose_name_plural = "spécialités"
        constraints = [
            models.UniqueConstraint(fields=["profession", "slug"], name="professions_specialty_unique_slug"),
        ]


class Skill(models.Model):
    """
    Compétence réutilisable par plusieurs métiers.

    `normalized_name` (minuscules, sans accents ni espaces superflus) est unique : il
    empêche les doublons « Soudure à l'arc » / « soudure a l arc ».
    Une compétence proposée par un utilisateur reste « à examiner » jusqu'à validation.
    """

    class Status(models.TextChoices):
        VALIDATED = "VALIDATED", "Validée"
        PENDING = "PENDING", "Proposée, à examiner"

    name = models.CharField("nom", max_length=100)
    normalized_name = models.CharField(max_length=100, unique=True, editable=False)
    description = models.TextField("description", blank=True)
    professions = models.ManyToManyField(Profession, related_name="skills", blank=True, verbose_name="métiers")
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.VALIDATED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    is_active = models.BooleanField("active", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "compétence"
        verbose_name_plural = "compétences"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.split())
        self.normalized_name = normalize_label(self.name)
        super().save(*args, **kwargs)


class ProfessionSuggestion(models.Model):
    """Métier manquant signalé par un utilisateur, examiné par l'administration."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        REJECTED = "REJECTED", "Refusée"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profession_suggestions")
    name = models.CharField("métier proposé", max_length=120)
    category = models.ForeignKey(ProfessionCategory, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.TextField("description", blank=True, max_length=1000)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING)
    review_note = models.TextField("réponse de l'administration", blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_profession = models.ForeignKey(Profession, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "suggestion de métier"
        verbose_name_plural = "suggestions de métiers"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name
