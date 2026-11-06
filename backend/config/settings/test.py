"""
Configuration des tests automatisés (pytest).

Proche de la production (DEBUG désactivé, gestionnaires d'erreurs réels),
avec un hachage de mot de passe rapide pour accélérer la suite.
"""

from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
API_DOCS_ENABLED = True
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []  # noqa: F405
AUTH_REFRESH_COOKIE["secure"] = False  # noqa: F405
SMS_BACKEND = "apps.core.sms.SimulatedSmsBackend"
OTP_DEV_EXPOSE_CODE = False  # les tests lisent le code via la boîte d'envoi simulée

# Fichiers téléversés pendant les tests : dossier temporaire (jamais media/ ni private_media/).
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

_TEST_FILES = Path(tempfile.mkdtemp(prefix="pmt-tests-"))
MEDIA_ROOT = _TEST_FILES / "media"
PRIVATE_MEDIA_ROOT = _TEST_FILES / "private"
STORAGES["private"]["OPTIONS"]["location"] = str(PRIVATE_MEDIA_ROOT)  # noqa: F405
