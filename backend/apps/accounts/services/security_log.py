"""Écriture du journal de sécurité (sans mot de passe, code OTP ni jeton)."""

from datetime import timedelta

from django.utils import timezone

from ..models import SecurityLog

Event = SecurityLog.Event

# Clés interdites dans `details` : protection contre une fuite accidentelle.
_FORBIDDEN_KEYS = {"password", "new_password", "code", "otp", "token", "access", "refresh"}


def get_client_ip(request) -> str | None:
    # REMOTE_ADDR uniquement : X-Forwarded-For ne sera pris en compte qu'avec un proxy de confiance (phase 9).
    return request.META.get("REMOTE_ADDR") if request is not None else None


def log_event(
    event: str,
    *,
    request=None,
    user=None,
    actor=None,
    phone_number: str = "",
    **details,
) -> SecurityLog:
    leaked = _FORBIDDEN_KEYS & set(details)
    if leaked:
        raise ValueError(f"Données sensibles interdites dans le journal : {sorted(leaked)}")
    if user is not None and not phone_number:
        phone_number = user.phone_number
    return SecurityLog.objects.create(
        event=event,
        user=user,
        actor=actor,
        phone_number=phone_number,
        ip_address=get_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""),
        details=details,
    )


def recent_login_failures(phone_number: str, minutes: int) -> int:
    """Échecs de connexion depuis la dernière connexion réussie, dans la fenêtre donnée."""
    since = timezone.now() - timedelta(minutes=minutes)
    last_success = (
        SecurityLog.objects.filter(phone_number=phone_number, event=Event.LOGIN_SUCCEEDED, created_at__gte=since)
        .order_by("-created_at")
        .values_list("created_at", flat=True)
        .first()
    )
    return SecurityLog.objects.filter(
        phone_number=phone_number,
        event=Event.LOGIN_FAILED,
        created_at__gte=last_success or since,
    ).count()


def oldest_failure_in_window(phone_number: str, minutes: int):
    since = timezone.now() - timedelta(minutes=minutes)
    return (
        SecurityLog.objects.filter(phone_number=phone_number, event=Event.LOGIN_FAILED, created_at__gte=since)
        .order_by("created_at")
        .values_list("created_at", flat=True)
        .first()
    )
