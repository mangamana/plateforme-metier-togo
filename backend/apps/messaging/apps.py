from django.apps import AppConfig


class MessagingConfig(AppConfig):
    """Messagerie interne entre clients et professionnels."""

    name = "apps.messaging"
    label = "messaging"
    verbose_name = "Messagerie"
