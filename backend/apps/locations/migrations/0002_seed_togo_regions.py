"""Pays et 5 régions du Togo (codes ISO 3166-2:TG). Voir apps/locations/seed_data.py."""

from django.db import migrations

from apps.locations.seed_data import COUNTRY, REGIONS, REGIONS_SOURCE


def seed(apps, schema_editor):
    Location = apps.get_model("locations", "Location")
    country, _ = Location.objects.get_or_create(
        code=COUNTRY["code"],
        defaults={
            "name": COUNTRY["name"],
            "slug": COUNTRY["slug"],
            "location_type": "COUNTRY",
            "country_code": "TG",
            "source": COUNTRY["source"],
        },
    )
    for code, name, slug in REGIONS:
        Location.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "slug": slug,
                "location_type": "REGION",
                "parent": country,
                "country_code": "TG",
                "source": REGIONS_SOURCE,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("locations", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
