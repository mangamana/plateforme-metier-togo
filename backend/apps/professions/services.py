"""Règles métier du référentiel : compétences sans doublon, suggestions de métiers."""

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.administration.services import record

from .models import Profession, ProfessionSuggestion, Skill
from .normalization import normalize_label

SKILL_NAME_MIN_LENGTH = 2


def find_or_propose_skill(name: str, user) -> Skill:
    """
    Retourne la compétence existante de même nom normalisé (sans casse ni accents),
    sinon crée une compétence « proposée » à examiner par l'administration.
    """
    cleaned = " ".join((name or "").split())
    if len(cleaned) < SKILL_NAME_MIN_LENGTH:
        raise ValidationError({"skill_name": ["Le nom de la compétence est trop court."]})
    existing = Skill.objects.filter(normalized_name=normalize_label(cleaned)).first()
    if existing:
        if not existing.is_active:
            raise ValidationError({"skill_name": ["Cette compétence n'est pas disponible."]})
        return existing
    try:
        with transaction.atomic():
            return Skill.objects.create(name=cleaned[:100], status=Skill.Status.PENDING, created_by=user)
    except IntegrityError:  # création simultanée du même nom
        return Skill.objects.get(normalized_name=normalize_label(cleaned))


def accept_suggestion(suggestion: ProfessionSuggestion, admin, note: str = "") -> Profession:
    """Crée le métier proposé (ou rattache un métier existant de même nom) et clôt la suggestion."""
    if suggestion.category is None:
        raise ValidationError("Choisissez d'abord une catégorie pour cette suggestion.")
    profession = Profession.objects.filter(slug=slugify(suggestion.name)[:140]).first()
    if profession is None:
        profession = Profession.objects.create(name=suggestion.name, category=suggestion.category)
    suggestion.status = ProfessionSuggestion.Status.ACCEPTED
    suggestion.created_profession = profession
    suggestion.reviewed_by = admin
    suggestion.reviewed_at = timezone.now()
    suggestion.review_note = note
    suggestion.save()
    record("profession_suggestion.accepted", target=suggestion, actor=admin, profession_id=profession.pk)
    return profession


def reject_suggestion(suggestion: ProfessionSuggestion, admin, note: str = "") -> None:
    suggestion.status = ProfessionSuggestion.Status.REJECTED
    suggestion.reviewed_by = admin
    suggestion.reviewed_at = timezone.now()
    suggestion.review_note = note
    suggestion.save()
    record("profession_suggestion.rejected", target=suggestion, actor=admin)
