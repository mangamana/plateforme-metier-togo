"""
Active les extensions PostgreSQL utilisées par la recherche (phase 3).

- pg_trgm et unaccent font partie de PostgreSQL (contrib) : toujours créées.
- postgis n'est créée que si elle est réellement disponible sur le serveur
  (image postgis/postgis dans Docker). Son état réel est exposé par
  GET /api/v1/health/db/ ; GeoDjango ne sera activé qu'en phase 3.
"""

from django.contrib.postgres.operations import CreateExtension
from django.db import migrations


def create_postgis_if_available(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'postgis'")
        if cursor.fetchone():
            cursor.execute("CREATE EXTENSION IF NOT EXISTS postgis")


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        CreateExtension("pg_trgm"),
        CreateExtension("unaccent"),
        migrations.RunPython(create_postgis_if_available, migrations.RunPython.noop),
    ]
