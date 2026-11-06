from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Comptes, authentification, rôles, vérification du téléphone et journal de sécurité."""

    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Comptes"

    def ready(self):
        from apps.core.signals import access_denied

        from . import schema  # noqa: F401  (enregistre l'extension OpenAPI de l'authentification JWT)
        from .services.security_log import Event, log_event

        def log_access_denied(sender, request, view_name, **kwargs):
            log_event(
                Event.ACCESS_DENIED,
                request=request,
                user=request.user,
                path=request.path,
                method=request.method,
                view=view_name,
            )

        access_denied.connect(log_access_denied, dispatch_uid="accounts_log_access_denied", weak=False)
