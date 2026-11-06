"""
Configuration de production.

Exige des variables d'environnement explicites : aucune valeur par défaut
permissive pour les hôtes, l'origine CORS ou le mode debug.
"""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import ALLOWED_HOSTS, AUTH_REFRESH_COOKIE, DEBUG, OTP_DEV_EXPOSE_CODE, SECRET_KEY, SMS_BACKEND, env

if DEBUG:
    raise ImproperlyConfigured("DJANGO_DEBUG doit être False en production.")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS doit être renseigné en production.")
if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.startswith("django-insecure")
    or "change-me" in SECRET_KEY
):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY doit être une clé longue et aléatoire.")
if SMS_BACKEND.endswith("SimulatedSmsBackend"):
    raise ImproperlyConfigured("Le fournisseur SMS simulé est interdit en production.")
if OTP_DEV_EXPOSE_CODE:
    raise ImproperlyConfigured("OTP_DEV_EXPOSE_CODE doit être False en production.")
if not AUTH_REFRESH_COOKIE["secure"]:
    raise ImproperlyConfigured("AUTH_COOKIE_SECURE doit être True en production (HTTPS).")

# HTTPS derrière le reverse proxy (Nginx)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
if not SECURE_HSTS_PRELOAD:
    # Le préchargement HSTS est difficilement réversible : il sera activé
    # une fois le nom de domaine définitif choisi (décision D-19).
    SILENCED_SYSTEM_CHECKS = ["security.W021"]
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
