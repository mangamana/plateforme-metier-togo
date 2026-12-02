from django.apps import AppConfig


class FeedConfig(AppConfig):
    """Fil de réalisations : les artisans publient photos et courtes vidéos, les clients défilent."""

    name = "apps.feed"
    label = "feed"
    verbose_name = "Fil de réalisations"
