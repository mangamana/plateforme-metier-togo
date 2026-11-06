from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from .tokens import TOKEN_VERSION_CLAIM


class VersionedJWTAuthentication(JWTAuthentication):
    """
    Authentification JWT qui refuse les jetons d'une ancienne « version » de l'utilisateur.

    Après un changement de mot de passe, une déconnexion globale ou une suspension,
    les access tokens déjà émis deviennent invalides sans attendre leur expiration.
    Les comptes inactifs (is_active=False) sont refusés par la classe parente.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if validated_token.get(TOKEN_VERSION_CLAIM) != user.token_version:
            raise InvalidToken("Session révoquée.")
        return user
