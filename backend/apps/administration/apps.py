from django.apps import AppConfig


class AdministrationConfig(AppConfig):
    """Journal d'audit des actions d'administration (suspension, vérification, décisions)."""

    name = "apps.administration"
    label = "administration"
    verbose_name = "Administration"
