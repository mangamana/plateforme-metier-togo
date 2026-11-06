"""Langues initiales (codes ISO 639). D'autres langues s'ajoutent depuis l'administration."""

from django.db import migrations

LANGUAGES = [
    ("Français", "fr"),
    ("Anglais", "en"),
    ("Éwé", "ee"),
    ("Mina (gen)", "gej"),
    ("Kabiyè", "kbp"),
    ("Tem (kotokoli)", "kdh"),
    ("Hausa", "ha"),
]


def seed(apps, schema_editor):
    Language = apps.get_model("profiles", "Language")
    for order, (name, code) in enumerate(LANGUAGES, start=1):
        Language.objects.get_or_create(name=name, defaults={"code": code, "display_order": order * 10})


class Migration(migrations.Migration):
    dependencies = [("profiles", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
