"""Vérifications techniques de l'état de la plateforme."""

import logging
import time

from django.db import DatabaseError, connection

logger = logging.getLogger(__name__)

# Extensions attendues par les phases suivantes (recherche, géographie).
EXPECTED_EXTENSIONS = ("postgis", "pg_trgm", "unaccent")


def check_database() -> dict:
    """
    Exécute une requête réelle sur PostgreSQL.

    Retourne un dictionnaire sans aucune information sensible
    (ni hôte, ni utilisateur, ni message d'erreur brut).
    """
    started = time.perf_counter()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.execute(
                "SELECT extname FROM pg_extension WHERE extname = ANY(%s)",
                [list(EXPECTED_EXTENSIONS)],
            )
            installed = {row[0] for row in cursor.fetchall()}
    except DatabaseError:
        logger.exception("Vérification de la base de données en échec")
        return {"status": "error", "database": "unreachable"}

    return {
        "status": "ok",
        "database": "reachable",
        "engine": "postgresql",
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        "extensions": {name: name in installed for name in EXPECTED_EXTENSIONS},
    }
