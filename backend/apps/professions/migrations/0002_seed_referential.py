"""Référentiel initial des métiers, spécialités et compétences (apps/professions/seed_data.py)."""

from django.db import migrations
from django.utils.text import slugify

from apps.professions.normalization import normalize_label
from apps.professions.seed_data import CATEGORIES


def seed(apps, schema_editor):
    Category = apps.get_model("professions", "ProfessionCategory")
    Profession = apps.get_model("professions", "Profession")
    Specialty = apps.get_model("professions", "ProfessionSpecialty")
    Skill = apps.get_model("professions", "Skill")

    for category_order, (category_name, icon, professions) in enumerate(CATEGORIES, start=1):
        category, _ = Category.objects.get_or_create(
            slug=slugify(category_name),
            defaults={"name": category_name, "icon": icon, "display_order": category_order * 10},
        )
        for profession_order, (name, specialties, skills) in enumerate(professions, start=1):
            profession, _ = Profession.objects.get_or_create(
                slug=slugify(name)[:140],
                defaults={"name": name, "category": category, "display_order": profession_order * 10},
            )
            for specialty_name in specialties:
                Specialty.objects.get_or_create(
                    profession=profession, slug=slugify(specialty_name)[:140], defaults={"name": specialty_name}
                )
            for skill_name in skills:
                skill, _ = Skill.objects.get_or_create(
                    normalized_name=normalize_label(skill_name),
                    defaults={"name": skill_name, "status": "VALIDATED"},
                )
                skill.professions.add(profession)


class Migration(migrations.Migration):
    dependencies = [("professions", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
