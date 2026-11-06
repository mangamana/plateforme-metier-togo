"""
Permissions DRF réutilisables par toutes les applications.

Le contrôle d'accès est TOUJOURS fait côté serveur ; le frontend ne fait que
masquer ce qui n'est pas autorisé pour le confort de l'utilisateur.

Exemples :
    permission_classes = [IsAuthenticated, HasRole.for_roles(RoleCode.PROFESSIONAL)]
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
"""

from rest_framework.permissions import BasePermission

from .roles import RoleCode


class HasRole(BasePermission):
    """Autorise si l'utilisateur possède au moins un des rôles actifs indiqués."""

    required_roles: tuple[str, ...] = ()
    message = "Votre compte ne dispose pas du rôle requis pour cette action."

    @classmethod
    def for_roles(cls, *codes: str) -> type["HasRole"]:
        return type(f"HasRole_{'_'.join(codes)}", (cls,), {"required_roles": codes})

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.has_role(*self.required_roles))


class IsPlatformAdmin(BasePermission):
    """Rôle ADMIN actif ou super-utilisateur."""

    message = "Action réservée aux administrateurs de la plateforme."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_platform_admin)


class CanManageRoleRequests(IsPlatformAdmin):
    """Examen des demandes de rôle : administrateurs uniquement (point d'extension futur)."""

    message = "Seuls les administrateurs peuvent examiner les demandes de rôle."


class IsPhoneVerified(BasePermission):
    message = "Vérifiez d'abord votre numéro de téléphone."
    code = "phone_not_verified"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.phone_verified)


class IsOwnerOrAdmin(BasePermission):
    """
    Permission objet : propriétaire de l'objet ou administrateur.
    L'objet doit exposer `user` (ou la vue définir `owner_field`).
    """

    message = "Vous n'avez pas accès à cette ressource."

    def has_object_permission(self, request, view, obj):
        owner = getattr(obj, getattr(view, "owner_field", "user"), None)
        return bool(
            request.user and request.user.is_authenticated and (owner == request.user or request.user.is_platform_admin)
        )


# Raccourcis lisibles pour les phases suivantes
IsProfessional = HasRole.for_roles(RoleCode.PROFESSIONAL)
IsVerificationAgent = HasRole.for_roles(RoleCode.VERIFICATION_AGENT, RoleCode.ADMIN)
IsModerator = HasRole.for_roles(RoleCode.MODERATOR, RoleCode.ADMIN)
