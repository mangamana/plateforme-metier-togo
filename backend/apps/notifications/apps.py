from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """Notifications centralisées : en application, extensibles à SMS, e-mail et push."""

    name = "apps.notifications"
    label = "notifications"
    verbose_name = "Notifications"
