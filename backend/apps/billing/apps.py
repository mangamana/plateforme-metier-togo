from django.apps import AppConfig


class BillingConfig(AppConfig):
    """Formules d'abonnement, transactions et confirmations de paiement."""

    name = "apps.billing"
    label = "billing"
    verbose_name = "Abonnements et paiements"
