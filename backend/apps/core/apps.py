from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Socle technique commun : santé, erreurs, pagination, modèles abstraits."""

    name = "apps.core"
    label = "core"
    verbose_name = "Socle technique"

    def ready(self):
        # Les images Linux minimales n'ont pas toujours /etc/mime.types : sans ces types, les
        # médias WebP/MP4 seraient servis en application/octet-stream (bloqués avec « nosniff »).
        import mimetypes

        mimetypes.add_type("image/webp", ".webp")
        mimetypes.add_type("video/mp4", ".mp4")
