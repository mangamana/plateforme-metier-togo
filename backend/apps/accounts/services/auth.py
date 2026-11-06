"""
Inscription, connexion, mots de passe et vérification du téléphone.

Les vues restent fines : elles valident les entrées puis appellent ces fonctions.
"""

import math

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.sms import get_sms_backend, mask_phone_number

from ..exceptions import AccountLocked, InvalidCredentials, InvalidRefreshToken, OtpError, SmsUnavailable
from ..models import PhoneVerification, User
from ..tokens import TOKEN_VERSION_CLAIM, TokenPair, blacklist_refresh_token, issue_tokens, revoke_all_tokens
from . import otp
from .roles import grant_default_role
from .security_log import Event, log_event, oldest_failure_in_window, recent_login_failures

Purpose = PhoneVerification.Purpose


def check_password_strength(password: str, user: User | None = None, field: str = "password") -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({field: list(exc.messages)}) from exc


# --------------------------------------------------------------------------
# Inscription
# --------------------------------------------------------------------------
def register_user(
    *, phone_number: str, password: str, first_name: str, last_name: str, email: str | None, request=None
) -> tuple[User, dict | None]:
    """
    Crée le compte avec le seul rôle CLIENT puis envoie le code de vérification.
    Retourne (utilisateur, informations d'envoi OTP ou None si l'envoi a échoué).
    """
    candidate = User(phone_number=phone_number, first_name=first_name, last_name=last_name, email=email)
    check_password_strength(password, user=candidate)

    with transaction.atomic():
        user = User.objects.create_user(
            phone_number=phone_number, password=password, first_name=first_name, last_name=last_name, email=email
        )
        grant_default_role(user, request=request)
        log_event(Event.REGISTERED, request=request, user=user)

    try:
        dispatch = otp.issue_otp(
            phone_number=user.phone_number, purpose=Purpose.PHONE_VERIFICATION, user=user, request=request
        )
        return user, dispatch.as_dict()
    except SmsUnavailable:
        # Le compte est créé ; l'utilisateur pourra redemander un code depuis la page de vérification.
        return user, None


# --------------------------------------------------------------------------
# Connexion / session
# --------------------------------------------------------------------------
def login(*, phone_number: str, password: str, request=None) -> tuple[User, TokenPair]:
    max_failures = settings.LOGIN_MAX_FAILURES
    window = settings.LOGIN_LOCKOUT_MINUTES

    # Le verrouillage s'applique au numéro, qu'un compte existe ou non (pas d'énumération).
    if recent_login_failures(phone_number, window) >= max_failures:
        oldest = oldest_failure_in_window(phone_number, window)
        wait = window * 60
        if oldest:
            wait = max(1, math.ceil(window * 60 - (timezone.now() - oldest).total_seconds()))
        log_event(Event.LOGIN_LOCKED, request=request, phone_number=phone_number)
        raise AccountLocked(wait)

    user = authenticate(request, phone_number=phone_number, password=password)
    if user is None:
        log_event(Event.LOGIN_FAILED, request=request, phone_number=phone_number)
        raise InvalidCredentials()

    user.last_login = timezone.now()
    user.save(update_fields=["last_login", "updated_at"])
    log_event(Event.LOGIN_SUCCEEDED, request=request, user=user)
    return user, issue_tokens(user)


def rotate_refresh_token(raw_refresh: str | None, request=None) -> tuple[User, TokenPair]:
    """Valide le refresh token du cookie, le révoque et en émet un nouveau."""
    if not raw_refresh:
        raise InvalidRefreshToken()
    try:
        token = RefreshToken(raw_refresh)  # signature, expiration et liste noire vérifiées
    except TokenError as exc:
        raise InvalidRefreshToken() from exc

    user = User.objects.filter(pk=token.get("user_id")).first()
    if user is None or not user.is_active or token.get(TOKEN_VERSION_CLAIM) != user.token_version:
        log_event(Event.TOKEN_REFRESH_REJECTED, request=request, user=user)
        blacklist_refresh_token(raw_refresh)
        raise InvalidRefreshToken()

    blacklist_refresh_token(raw_refresh)
    return user, issue_tokens(user)


def logout(raw_refresh: str | None, request=None) -> None:
    """Révoque le refresh token ; l'utilisateur est identifié par ce jeton (même si l'access a expiré)."""
    user = None
    if raw_refresh:
        try:
            user = User.objects.filter(pk=RefreshToken(raw_refresh).get("user_id")).first()
        except TokenError:
            user = None
        blacklist_refresh_token(raw_refresh)
    log_event(Event.LOGOUT, request=request, user=user)


def logout_all(user: User, request=None) -> None:
    revoke_all_tokens(user)
    log_event(Event.LOGOUT_ALL, request=request, user=user)


# --------------------------------------------------------------------------
# Mots de passe
# --------------------------------------------------------------------------
def change_password(user: User, *, current_password: str, new_password: str, request=None) -> TokenPair:
    if not user.check_password(current_password):
        raise ValidationError({"current_password": ["Mot de passe actuel incorrect."]})
    if current_password == new_password:
        raise ValidationError({"new_password": ["Le nouveau mot de passe doit être différent de l'actuel."]})
    check_password_strength(new_password, user=user, field="new_password")
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_tokens(user)  # déconnecte les autres appareils
    log_event(Event.PASSWORD_CHANGED, request=request, user=user)
    return issue_tokens(user)  # la session courante reste ouverte


def request_password_reset(phone_number: str, request=None) -> dict:
    """
    Envoie un code si un compte actif existe. La réponse est identique dans tous les cas
    afin de ne pas révéler l'existence d'un compte.
    """
    generic = {
        "phone_number_masked": mask_phone_number(phone_number),
        "expires_in": settings.OTP_TTL_SECONDS,
        "resend_available_in": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "delivery": "simulated" if get_sms_backend().simulated else "sms",
    }
    user = User.objects.filter(phone_number=phone_number, is_active=True).first()
    log_event(Event.PASSWORD_RESET_REQUESTED, request=request, user=user, phone_number=phone_number)
    if user is None:
        return generic
    dispatch = otp.issue_otp(phone_number=phone_number, purpose=Purpose.PASSWORD_RESET, user=user, request=request)
    return {**generic, **dispatch.as_dict()}


def confirm_password_reset(*, phone_number: str, code: str, new_password: str, request=None) -> None:
    # Robustesse vérifiée AVANT de chercher le compte : la réponse ne dépend pas de son existence.
    check_password_strength(new_password, field="new_password")
    user = User.objects.filter(phone_number=phone_number, is_active=True).first()
    if user is None:
        # Même erreur qu'un code faux : aucune information sur l'existence du compte.
        raise OtpError("Code invalide ou expiré.")
    otp.verify_otp(phone_number=phone_number, purpose=Purpose.PASSWORD_RESET, code=code, request=request, user=user)

    with transaction.atomic():
        user.set_password(new_password)
        # Recevoir le SMS prouve la possession du numéro.
        if not user.phone_verified:
            user.phone_verified = True
            user.phone_verified_at = timezone.now()
        user.save(update_fields=["password", "phone_verified", "phone_verified_at", "updated_at"])
        revoke_all_tokens(user)
    log_event(Event.PASSWORD_RESET_COMPLETED, request=request, user=user)


# --------------------------------------------------------------------------
# Vérification du téléphone
# --------------------------------------------------------------------------
def send_phone_verification(user: User, request=None, *, resend: bool = False) -> dict:
    if user.phone_verified:
        raise ValidationError({"phone_number": ["Votre numéro est déjà vérifié."]}, code="phone_already_verified")
    if (
        resend
        and not PhoneVerification.objects.filter(
            phone_number=user.phone_number, purpose=Purpose.PHONE_VERIFICATION
        ).exists()
    ):
        raise OtpError("Aucun code n'a encore été envoyé. Demandez un premier code.", code="otp_not_found")
    dispatch = otp.issue_otp(
        phone_number=user.phone_number, purpose=Purpose.PHONE_VERIFICATION, user=user, request=request
    )
    return dispatch.as_dict()


def verify_phone(user: User, code: str, request=None) -> User:
    if user.phone_verified:
        return user
    otp.verify_otp(
        phone_number=user.phone_number, purpose=Purpose.PHONE_VERIFICATION, code=code, request=request, user=user
    )
    user.phone_verified = True
    user.phone_verified_at = timezone.now()
    user.save(update_fields=["phone_verified", "phone_verified_at", "updated_at"])
    log_event(Event.PHONE_VERIFIED, request=request, user=user)
    return user


def phone_verification_status(user: User) -> dict:
    return {
        "phone_verified": user.phone_verified,
        "phone_number_masked": mask_phone_number(user.phone_number),
        "resend_available_in": otp.seconds_until_resend(user.phone_number, Purpose.PHONE_VERIFICATION),
        "has_active_code": PhoneVerification.objects.filter(
            phone_number=user.phone_number,
            purpose=Purpose.PHONE_VERIFICATION,
            verified_at__isnull=True,
            invalidated_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).exists(),
    }


# --------------------------------------------------------------------------
# Informations personnelles
# --------------------------------------------------------------------------
def update_profile(user: User, data: dict, request=None) -> User:
    changed = [field for field, value in data.items() if getattr(user, field) != value]
    if not changed:
        return user
    if "email" in changed:
        user.email_verified = False
        changed.append("email_verified")
    for field in changed:
        if field != "email_verified":
            setattr(user, field, data[field])
    user.save(update_fields=[*changed, "updated_at"])
    log_event(Event.PROFILE_UPDATED, request=request, user=user, fields=sorted(set(changed)))
    return user
