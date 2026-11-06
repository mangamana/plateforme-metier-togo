"""Configuration de développement local (Docker ou environnement virtuel)."""

from .base import *  # noqa: F403
from .base import AUTH_REFRESH_COOKIE, REST_FRAMEWORK, env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=True)

# Interface navigable de DRF utile en développement uniquement.
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

# Cookies sans HTTPS en local ; fournisseur SMS simulé (aucun SMS réel envoyé).
AUTH_REFRESH_COOKIE["secure"] = env.bool("AUTH_COOKIE_SECURE", default=False)
SMS_BACKEND = env.str("SMS_BACKEND", default="apps.core.sms.SimulatedSmsBackend")
OTP_DEV_EXPOSE_CODE = env.bool("OTP_DEV_EXPOSE_CODE", default=True)
