import pytest
from django.db import connection

pytestmark = pytest.mark.django_db


def test_django_uses_postgresql():
    assert connection.vendor == "postgresql"


def test_database_connection_executes_query():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('server_encoding')")
        (encoding,) = cursor.fetchone()
    assert encoding == "UTF8"


def installed_extensions():
    with connection.cursor() as cursor:
        cursor.execute("SELECT extname FROM pg_extension")
        return {row[0] for row in cursor.fetchall()}


def test_search_extensions_installed():
    assert {"pg_trgm", "unaccent"} <= installed_extensions()


def test_postgis_extension_installed():
    """Échoue volontairement si la base n'est pas l'image PostGIS (environnement de référence : Docker)."""
    assert "postgis" in installed_extensions()
    with connection.cursor() as cursor:
        cursor.execute("SELECT ST_AsText(ST_SetSRID(ST_MakePoint(1.2255, 6.1375), 4326))")
        assert cursor.fetchone()[0] == "POINT(1.2255 6.1375)"
