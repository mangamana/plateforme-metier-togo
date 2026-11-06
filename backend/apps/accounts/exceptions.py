"""
Erreurs métier de l'authentification.

Chaque exception porte un code stable (`default_code`) renvoyé au frontend dans le
format d'erreur unique de l'API : {"code", "message"}.
"""

from rest_framework import status
from rest_framework.exceptions import APIException


class InvalidCredentials(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "invalid_credentials"
    default_detail = "Numéro de téléphone ou mot de passe incorrect."


class AccountLocked(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "account_locked"
    default_detail = "Trop de tentatives de connexion. Réessayez dans quelques minutes."

    def __init__(self, wait_seconds: int):
        super().__init__()
        self.wait = wait_seconds


class InvalidRefreshToken(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "session_expired"
    default_detail = "Votre session a expiré. Veuillez vous reconnecter."


class OtpError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "otp_invalid"
    default_detail = "Code invalide."


class OtpNotFound(OtpError):
    default_code = "otp_not_found"
    default_detail = "Aucun code actif. Demandez un nouveau code."


class OtpExpired(OtpError):
    default_code = "otp_expired"
    default_detail = "Ce code a expiré. Demandez un nouveau code."


class OtpAttemptsExceeded(OtpError):
    default_code = "otp_attempts_exceeded"
    default_detail = "Nombre maximal de tentatives atteint. Demandez un nouveau code."


class OtpRateLimited(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "otp_rate_limited"
    default_detail = "Veuillez patienter avant de demander un nouveau code."

    def __init__(self, wait_seconds: int, detail: str | None = None):
        super().__init__(detail)
        self.wait = wait_seconds


class SmsUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "sms_unavailable"
    default_detail = "L'envoi de SMS est momentanément indisponible. Réessayez plus tard."


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "Cette opération est en conflit avec l'état actuel."
