"""
Émission, rotation et révocation des jetons JWT ; cookie du refresh token.

- Access token : courte durée, renvoyé dans le corps JSON, conservé en mémoire par le frontend.
- Refresh token : cookie httpOnly limité au chemin /api/v1/auth/, rotation à chaque usage,
  ancien jeton placé en liste noire.
- Claim « tv » (token version) : comparé à User.token_version à chaque requête ;
  l'incrémenter invalide immédiatement tous les jetons existants de l'utilisateur.
"""

from dataclasses import dataclass

from django.conf import settings
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

TOKEN_VERSION_CLAIM = "tv"


@dataclass(frozen=True)
class TokenPair:
    access: str
    refresh: str
    access_expires_in: int  # secondes


def issue_tokens(user) -> TokenPair:
    refresh = RefreshToken.for_user(user)
    refresh[TOKEN_VERSION_CLAIM] = user.token_version
    access = refresh.access_token  # copie les claims du refresh, dont « tv »
    return TokenPair(
        access=str(access),
        refresh=str(refresh),
        access_expires_in=int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
    )


def blacklist_refresh_token(raw_token: str) -> None:
    """Révoque un refresh token ; silencieux s'il est déjà invalide ou expiré."""
    try:
        RefreshToken(raw_token).blacklist()
    except TokenError:
        pass


def revoke_all_tokens(user) -> None:
    """Révoque toutes les sessions : liste noire des refresh tokens + nouvelle version de jeton."""
    for token in OutstandingToken.objects.filter(user=user).exclude(blacklistedtoken__isnull=False):
        BlacklistedToken.objects.get_or_create(token=token)
    user.token_version += 1
    user.save(update_fields=["token_version", "updated_at"])


def set_refresh_cookie(response, raw_refresh: str) -> None:
    cookie = settings.AUTH_REFRESH_COOKIE
    response.set_cookie(
        cookie["name"],
        raw_refresh,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path=cookie["path"],
        domain=cookie["domain"],
        secure=cookie["secure"],
        httponly=True,
        samesite=cookie["samesite"],
    )


def clear_refresh_cookie(response) -> None:
    cookie = settings.AUTH_REFRESH_COOKIE
    response.delete_cookie(cookie["name"], path=cookie["path"], domain=cookie["domain"], samesite=cookie["samesite"])


def read_refresh_cookie(request) -> str | None:
    return request.COOKIES.get(settings.AUTH_REFRESH_COOKIE["name"]) or None
