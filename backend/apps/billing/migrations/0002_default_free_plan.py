from django.db import migrations


def create_free_plan(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    Plan.objects.get_or_create(
        code="gratuit",
        defaults={
            "name": "Gratuit",
            "description": "Accès de base à la plateforme.",
            "features": "Profil et recherche\nMessagerie\nAnnonces et candidatures",
            "price": 0,
            "duration_days": 3650,
            "display_order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunPython(create_free_plan, migrations.RunPython.noop)]
