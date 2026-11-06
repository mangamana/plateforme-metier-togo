"""
Canaux de diffusion des notifications.

- `in_app` : toujours disponible (enregistrement en base, affiché dans l'application).
- `sms` : disponible UNIQUEMENT si NOTIFICATION_SMS_ENABLED=True et si un fournisseur SMS RÉEL est configuré
  (ni le fournisseur simulé, ni « désactivé »). Sinon aucun SMS n'est envoyé et rien n'est annoncé comme envoyé.
- `email` : aucun fournisseur d'e-mail n'existe encore ; le canal est déclaré mais indisponible.
- `push` : réservé (futur).
Ajouter un canal = l'ajouter ici ; le service de notification n'a pas à changer.
"""

import logging

from django.conf import settings

from apps.core.sms import DisabledSmsBackend, SimulatedSmsBackend, SmsUnavailableError, get_sms_backend

logger = logging.getLogger(__name__)


def sms_available() -> bool:
    if not getattr(settings, "NOTIFICATION_SMS_ENABLED", False):
        return False
    backend = get_sms_backend()
    return not isinstance(backend, DisabledSmsBackend | SimulatedSmsBackend)


def available_channels() -> dict[str, bool]:
    return {"in_app": True, "sms": sms_available(), "email": False}


def deliver_sms(user, title: str, body: str) -> bool:
    """Envoie un SMS réel ; retourne False (sans erreur) si le canal est indisponible ou en échec."""
    if not (sms_available() and user.phone_verified):
        return False
    try:
        get_sms_backend().send(user.phone_number, f"{title}. {body}".strip()[:160])
    except SmsUnavailableError:
        logger.warning("Notification SMS non envoyée : fournisseur indisponible.")
        return False
    return True
