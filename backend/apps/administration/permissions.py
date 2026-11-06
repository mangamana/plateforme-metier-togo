"""
Permissions de l'API d'administration (`/api/v1/admin/…`).

- `IsPlatformAdmin` (déjà défini dans `apps.accounts.permissions`) : rôle ADMIN actif ou super-utilisateur.
- `IsSuperAdmin` : super-utilisateur actif uniquement, pour les actions les plus sensibles
  (rôles administratifs, paramètres, exports de comptes).

Il n'existe qu'un seul système de rôles (celui des phases précédentes) : « Super Administrateur » désigne un compte
`is_superuser`. Aucun droit d'administration n'est attribué automatiquement.
"""

from rest_framework.permissions import BasePermission

from apps.accounts.permissions import IsPlatformAdmin  # noqa: F401  (réexporté)


class IsSuperAdmin(BasePermission):
    message = "Action réservée aux super-administrateurs."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_superuser)


def client_ip(request) -> str | None:
    """Adresse IP de la requête (transmise par le proxy de confiance si configuré)."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")) or None
