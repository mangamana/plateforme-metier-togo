from django.conf import settings
from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from .views import DatabaseHealthView, HealthView, LanguageListView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("health/db/", DatabaseHealthView.as_view(), name="health-db"),
    path("ui-languages/", LanguageListView.as_view(), name="languages"),
]

# Documentation interactive : activée en développement, désactivable en production.
if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("schema/", SpectacularAPIView.as_view(), name="schema"),
        path("docs/", SpectacularSwaggerView.as_view(url_name="v1:schema"), name="docs"),
    ]
