"""
Codes à usage unique (OTP) envoyés par SMS.

Sécurité :
- code à 6 chiffres tiré avec `secrets` ; seule une empreinte HMAC-SHA256 salée est stockée ;
- comparaison en temps constant ; durée de validité, nombre d'essais et renvois limités ;
- l'émission d'un nouveau code invalide les codes précédents du même usage ;
- le code n'apparaît jamais dans les journaux. Il n'est renvoyé dans la réponse API
  qu'avec le fournisseur simulé ET OTP_DEV_EXPOSE_CODE=True (interdit en production).
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.core.sms import SmsUnavailableError, get_sms_backend, mask_phone_number

from ..exceptions import OtpAttemptsExceeded, OtpError, OtpExpired, OtpNotFound, OtpRateLimited, SmsUnavailable
from ..models import PhoneVerification
from .security_log import Event, log_event

Purpose = PhoneVerification.Purpose

MESSAGES = {
    Purpose.PHONE_VERIFICATION: "Votre code de vérification est {code}. Il expire dans {minutes} min. "
    "Ne le communiquez à personne.",
    Purpose.PASSWORD_RESET: "Code de réinitialisation de votre mot de passe : {code}. Il expire dans {minutes} min. "
    "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
}


@dataclass(frozen=True)
class OtpDispatch:
    """Résultat d'un envoi, sérialisé tel quel dans la réponse API."""

    phone_number_masked: str
    expires_in: int
    resend_available_in: int
    delivery: str  # "sms" (fournisseur réel) ou "simulated" (aucun SMS envoyé)
    dev_code: str | None = None

    def as_dict(self) -> dict:
        data = {
            "phone_number_masked": self.phone_number_masked,
            "expires_in": self.expires_in,
            "resend_available_in": self.resend_available_in,
            "delivery": self.delivery,
        }
        if self.dev_code is not None:
            data["dev_code"] = self.dev_code
        return data


def _hash_code(code: str, salt: str) -> str:
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{salt}:{code}".encode(), hashlib.sha256).hexdigest()


def _generate_code() -> str:
    return "".join(str(secrets.randbelow(10)) for _ in range(settings.OTP_LENGTH))


def _latest(phone_number: str, purpose: str) -> PhoneVerification | None:
    return PhoneVerification.objects.filter(phone_number=phone_number, purpose=purpose).order_by("-created_at").first()


def seconds_until_resend(phone_number: str, purpose: str) -> int:
    last = _latest(phone_number, purpose)
    if last is None:
        return 0
    elapsed = (timezone.now() - last.created_at).total_seconds()
    return max(0, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))


def check_send_allowed(phone_number: str, purpose: str) -> None:
    """Délai minimal entre deux envois et quota horaire par numéro."""
    wait = seconds_until_resend(phone_number, purpose)
    if wait > 0:
        raise OtpRateLimited(wait, f"Veuillez patienter {wait} secondes avant de demander un nouveau code.")
    one_hour_ago = timezone.now() - timedelta(hours=1)
    sent_last_hour = PhoneVerification.objects.filter(phone_number=phone_number, created_at__gte=one_hour_ago)
    if sent_last_hour.count() >= settings.OTP_MAX_SENDS_PER_HOUR:
        oldest = sent_last_hour.order_by("created_at").first()
        wait = max(1, int((oldest.created_at + timedelta(hours=1) - timezone.now()).total_seconds()))
        raise OtpRateLimited(wait, "Nombre maximal de codes atteint pour ce numéro. Réessayez plus tard.")


def issue_otp(*, phone_number: str, purpose: str, user=None, request=None) -> OtpDispatch:
    """Crée un nouveau code, invalide les précédents et l'envoie par SMS."""
    check_send_allowed(phone_number, purpose)

    backend = get_sms_backend()
    code = _generate_code()
    salt = secrets.token_hex(16)
    now = timezone.now()

    with transaction.atomic():
        PhoneVerification.objects.filter(
            phone_number=phone_number, purpose=purpose, verified_at__isnull=True, invalidated_at__isnull=True
        ).update(invalidated_at=now)
        verification = PhoneVerification.objects.create(
            user=user,
            phone_number=phone_number,
            purpose=purpose,
            code_hash=_hash_code(code, salt),
            salt=salt,
            expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            delivery_provider=backend.name,
            ip_address=request.META.get("REMOTE_ADDR") if request is not None else None,
        )

    message = MESSAGES[purpose].format(code=code, minutes=settings.OTP_TTL_SECONDS // 60)
    try:
        backend.send(phone_number, message)
    except SmsUnavailableError as exc:
        # Code jamais délivré : supprimé pour ne compter ni dans le délai de renvoi ni dans le quota.
        verification.delete()
        raise SmsUnavailable() from exc

    log_event(
        Event.OTP_SENT, request=request, user=user, phone_number=phone_number, purpose=purpose, provider=backend.name
    )

    expose = backend.simulated and settings.OTP_DEV_EXPOSE_CODE
    return OtpDispatch(
        phone_number_masked=mask_phone_number(phone_number),
        expires_in=settings.OTP_TTL_SECONDS,
        resend_available_in=settings.OTP_RESEND_COOLDOWN_SECONDS,
        delivery="simulated" if backend.simulated else "sms",
        dev_code=code if expose else None,
    )


def verify_otp(*, phone_number: str, purpose: str, code: str, request=None, user=None) -> PhoneVerification:
    """
    Vérifie le code le plus récent. Lève une OtpError explicite en cas d'échec.
    Chaque échec consomme une tentative ; à la dernière, le code est invalidé.
    """
    with transaction.atomic():
        verification = (
            PhoneVerification.objects.select_for_update()
            .filter(phone_number=phone_number, purpose=purpose, verified_at__isnull=True, invalidated_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if verification is None:
            raise OtpNotFound()
        now = timezone.now()
        if verification.expires_at <= now:
            verification.invalidated_at = now
            verification.save(update_fields=["invalidated_at"])
            raise OtpExpired()
        if verification.attempts >= verification.max_attempts:
            verification.invalidated_at = now
            verification.save(update_fields=["invalidated_at"])
            raise OtpAttemptsExceeded()

        if not hmac.compare_digest(_hash_code(str(code), verification.salt), verification.code_hash):
            PhoneVerification.objects.filter(pk=verification.pk).update(attempts=F("attempts") + 1)
            verification.refresh_from_db(fields=["attempts"])
            remaining = verification.max_attempts - verification.attempts
            if remaining <= 0:
                verification.invalidated_at = now
                verification.save(update_fields=["invalidated_at"])
            failed = True
        else:
            verification.verified_at = now
            verification.save(update_fields=["verified_at"])
            failed = False

    if failed:
        log_event(
            Event.OTP_FAILED,
            request=request,
            user=user,
            phone_number=phone_number,
            purpose=purpose,
            remaining_attempts=max(remaining, 0),
        )
        if remaining <= 0:
            raise OtpAttemptsExceeded()
        plural = "s" if remaining > 1 else ""
        raise OtpError(f"Code incorrect. Il vous reste {remaining} tentative{plural}.")
    return verification
