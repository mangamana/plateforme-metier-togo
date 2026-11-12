from django.apps import AppConfig


class HousingConfig(AppConfig):
    """Logements à louer ou à vendre, photos et demandes de visite."""

    name = "apps.housing"
    label = "housing"
    verbose_name = "Logements"
