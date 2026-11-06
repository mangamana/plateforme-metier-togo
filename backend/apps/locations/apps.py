from django.apps import AppConfig


class LocationsConfig(AppConfig):
    """Référentiel géographique hiérarchique (pays → régions → … → quartiers / villages)."""

    name = "apps.locations"
    label = "locations"
    verbose_name = "Localités"
