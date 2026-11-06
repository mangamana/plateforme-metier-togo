"""
Envoi de SMS derrière une interface interchangeable (settings.SMS_BACKEND).

Fournisseurs disponibles :
- SimulatedSmsBackend : développement et tests. **N'envoie aucun SMS.** Les messages
  sont conservés en mémoire (boîte d'envoi de test) et jamais écrits dans les journaux.
  Interdit en production (config/settings/production.py).
- DisabledSmsBackend : valeur par défaut hors développement. Refuse tout envoi tant
  qu'aucun fournisseur réel n'est configuré (décision D-04).

Un fournisseur réel s'ajoute en sous-classant BaseSmsBackend puis en renseignant
SMS_BACKEND dans .env.
"""

import logging
from collections import deque
from dataclasses import dataclass, field

from django.conf import settings
from django.utils import timezone
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class SmsUnavailableError(Exception):
    """Aucun fournisseur SMS n'est en mesure d'envoyer le message."""


@dataclass(frozen=True)
class SmsResult:
    provider: str
    simulated: bool
    provider_message_id: str = ""


@dataclass(frozen=True)
class OutboxMessage:
    to: str
    body: str
    created_at: object = field(default_factory=timezone.now)


def mask_phone_number(phone_number: str) -> str:
    """+22890123456 -> +228••••3456 (affichage et journaux)."""
    if len(phone_number) <= 8:
        return "••••"
    return f"{phone_number[:4]}{'•' * (len(phone_number) - 8)}{phone_number[-4:]}"


class BaseSmsBackend:
    name = "base"
    simulated = False

    def send(self, to: str, body: str) -> SmsResult:  # pragma: no cover - interface
        raise NotImplementedError


class SimulatedSmsBackend(BaseSmsBackend):
    """Fournisseur de test : aucun SMS n'est réellement envoyé."""

    name = "simulated"
    simulated = True
    outbox: deque[OutboxMessage] = deque(maxlen=50)

    def send(self, to: str, body: str) -> SmsResult:
        self.outbox.append(OutboxMessage(to=to, body=body))
        # Le contenu (qui peut contenir un code) n'est jamais journalisé.
        logger.info("[SMS SIMULÉ — NON ENVOYÉ] destinataire %s", mask_phone_number(to))
        return SmsResult(provider=self.name, simulated=True)

    @classmethod
    def clear_outbox(cls) -> None:
        cls.outbox.clear()


class DisabledSmsBackend(BaseSmsBackend):
    """Aucun fournisseur configuré : l'envoi échoue explicitement."""

    name = "disabled"

    def send(self, to: str, body: str) -> SmsResult:
        logger.warning("Envoi SMS refusé : aucun fournisseur SMS n'est configuré (SMS_BACKEND).")
        raise SmsUnavailableError("Aucun fournisseur SMS n'est configuré.")


def get_sms_backend() -> BaseSmsBackend:
    return import_string(settings.SMS_BACKEND)()


def send_sms(to: str, body: str) -> SmsResult:
    return get_sms_backend().send(to, body)
