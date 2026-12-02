"""Routage principal. Toute l'API est versionnée sous /api/v1/."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from apps.core.media import serve_media

api_v1_patterns = [
    path("", include("apps.core.urls")),
    path("auth/", include("apps.accounts.urls")),
    path("locations/", include("apps.locations.urls")),
    path("", include("apps.professions.urls")),
    path("", include("apps.profiles.urls")),
    path("", include("apps.organizations.urls")),
    path("", include("apps.services.urls")),
    path("", include("apps.quotes.urls")),
    path("", include("apps.messaging.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.reviews.urls")),
    path("", include("apps.training.urls")),
    path("", include("apps.jobs.urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.billing.urls")),
    path("", include("apps.assistant.urls")),
    path("", include("apps.housing.urls")),
    path("", include("apps.domestic.urls")),
    path("", include("apps.feed.urls")),
    path("", include("apps.administration.api_urls")),
]

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/v1/", include((api_v1_patterns, "api"), namespace="v1")),
]

# Médias publics servis par Django en développement uniquement (Nginx ou S3 en production).
# Les documents privés (PRIVATE_MEDIA_ROOT) ne sont JAMAIS servis ainsi.
if settings.DEBUG:
    urlpatterns += [
        re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.*)$", serve_media, {"document_root": settings.MEDIA_ROOT})
    ]

# Réponses JSON pour les erreurs survenant hors des vues DRF (URL inconnue, erreur serveur).
handler404 = "apps.core.views.handler404"
handler500 = "apps.core.views.handler500"
