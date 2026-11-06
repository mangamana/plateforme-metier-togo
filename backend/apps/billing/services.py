"""Règles métier des abonnements et des paiements."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.administration.services import record
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.services.exceptions import InvalidTransition

from .models import Plan, ProviderEvent, Subscription, Transaction

TStatus = Transaction.Status
REMINDER_DAYS = 5
CURRENCY = "XOF"


class NotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "payments_not_configured"
    default_detail = "Le paiement en ligne n'est pas encore activé sur cette plateforme."


def provider_name() -> str:
    return (settings.PAYMENT_PROVIDER or "none").strip().lower()


def provider_status() -> dict:
    name = provider_name()
    return {
        "provider": name,
        "enabled": name != "none",
        "test_mode": name == "test",
        "message": {
            "none": "Le paiement en ligne n'est pas encore activé : aucune transaction ne peut être effectuée.",
            "test": "ENVIRONNEMENT DE TEST : les transactions sont simulées, aucun argent réel n'est débité.",
        }.get(name, ""),
    }


def active_subscription(user) -> Subscription | None:
    return (
        Subscription.objects.select_related("plan")
        .filter(user=user, status=Subscription.Status.ACTIVE, ends_at__gt=timezone.now())
        .first()
    )


def _activate(user, plan: Plan, is_test: bool) -> Subscription:
    now = timezone.now()
    current = Subscription.objects.select_for_update().filter(user=user, status=Subscription.Status.ACTIVE).first()
    start = now
    if current is not None:
        if current.plan_id == plan.pk and current.ends_at > now:
            start = current.ends_at  # renouvellement : la nouvelle période suit l'actuelle
        current.status = Subscription.Status.CANCELLED if current.plan_id != plan.pk else Subscription.Status.EXPIRED
        current.save(update_fields=["status", "updated_at"])
    subscription = Subscription.objects.create(
        user=user,
        plan=plan,
        starts_at=start,
        ends_at=start + timedelta(days=plan.duration_days),
        is_test=is_test,
    )
    notify(
        user,
        NotificationType.BILLING,
        "Abonnement activé",
        f"{plan.name} jusqu'au {subscription.ends_at:%d/%m/%Y}",
        "/subscriptions",
    )
    return subscription


def subscribe(user, plan: Plan, idempotency_key: str) -> tuple[Transaction | None, Subscription | None]:
    """
    Formule gratuite : activée immédiatement. Formule payante : crée une transaction « en attente »
    (idempotente) ; l'abonnement n'est activé qu'à la confirmation serveur du paiement.
    """
    if not plan.is_active:
        raise NotFound("Formule introuvable.")
    if plan.price == 0:
        with transaction.atomic():
            return None, _activate(user, plan, is_test=False)
    if provider_name() == "none":
        raise NotConfigured()
    key = (idempotency_key or "").strip()[:80]
    if not key:
        raise ValidationError({"idempotency_key": ["Une clé d'idempotence est obligatoire."]})
    existing = Transaction.objects.filter(user=user, idempotency_key=key).first()
    if existing:
        if existing.plan_id != plan.pk:
            raise Conflict("Cette clé d'idempotence a déjà servi pour une autre formule.", code="idempotency_conflict")
        return existing, None
    try:
        with transaction.atomic():
            created = Transaction.objects.create(
                user=user,
                plan=plan,
                amount=plan.price,
                currency=CURRENCY,
                provider=provider_name(),
                reference="TX" + secrets.token_hex(8).upper(),
                idempotency_key=key,
                is_test=provider_name() == "test",
            )
    except IntegrityError:
        return Transaction.objects.get(user=user, idempotency_key=key), None
    return created, None


def sign(body: bytes) -> str:
    secret = settings.PAYMENT_WEBHOOK_SECRET
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(body: bytes, header: str) -> bool:
    if not settings.PAYMENT_WEBHOOK_SECRET:
        raise NotConfigured("La vérification des confirmations de paiement n'est pas configurée.")
    return hmac.compare_digest(sign(body), (header or "").strip())


def settle(
    reference: str,
    outcome: str,
    event_id: str,
    amount: int | None,
    currency: str,
    provider_reference: str = "",
    reason: str = "",
) -> Transaction:
    """
    Confirmation serveur-à-serveur : montant et devise sont comparés à ceux enregistrés côté serveur ; un
    événement déjà traité (même identifiant) ne produit aucun effet.
    """
    if outcome not in ("succeeded", "failed", "cancelled"):
        raise ValidationError({"status": ["Statut inconnu."]})
    with transaction.atomic():
        tx = (
            Transaction.objects.select_for_update(of=("self",))
            .select_related("plan", "user")
            .filter(reference=reference)
            .first()
        )
        if tx is None:
            raise NotFound("Transaction introuvable.")
        if ProviderEvent.objects.filter(provider=tx.provider, event_id=event_id).exists():
            return tx  # rejeu : déjà traité
        if tx.status != TStatus.PENDING:
            ProviderEvent.objects.create(provider=tx.provider, event_id=event_id, transaction=tx, outcome="ignored")
            return tx
        if outcome == "succeeded" and (amount != tx.amount or (currency or "").upper() != tx.currency):
            tx.status, tx.failure_reason = TStatus.FAILED, "Montant ou devise différents de la commande."
            tx.settled_at = timezone.now()
            tx.save(update_fields=["status", "failure_reason", "settled_at", "updated_at"])
            ProviderEvent.objects.create(provider=tx.provider, event_id=event_id, transaction=tx, outcome="mismatch")
            record("payment.amount_mismatch", target=tx, actor=None, expected=tx.amount, received=amount)
            return tx
        tx.provider_reference = provider_reference[:120]
        tx.settled_at = timezone.now()
        if outcome == "succeeded":
            tx.status = TStatus.SUCCEEDED
            tx.subscription = _activate(tx.user, tx.plan, is_test=tx.is_test)
        else:
            tx.status = TStatus.FAILED if outcome == "failed" else TStatus.CANCELLED
            tx.failure_reason = reason[:200]
        tx.save()
        ProviderEvent.objects.create(provider=tx.provider, event_id=event_id, transaction=tx, outcome=outcome)
    return tx


def test_confirm(user, transaction_id, outcome: str = "succeeded") -> Transaction:
    """Confirmation de test : n'existe que si PAYMENT_PROVIDER=test ; la transaction reste marquée `is_test`."""
    if provider_name() != "test":
        raise PermissionDenied("La confirmation de test n'est pas disponible.", code="test_mode_disabled")
    tx = Transaction.objects.filter(pk=transaction_id, user=user).first()
    if tx is None:
        raise NotFound("Transaction introuvable.")
    if not tx.is_test:
        raise PermissionDenied("Cette transaction n'est pas une transaction de test.", code="not_a_test_transaction")
    return settle(
        tx.reference, outcome, event_id=f"test-{tx.reference}-{outcome}", amount=tx.amount, currency=tx.currency
    )


def cancel_subscription(user) -> Subscription:
    """Désactive le renouvellement ; l'abonnement reste valable jusqu'à son échéance."""
    subscription = active_subscription(user)
    if subscription is None:
        raise InvalidTransition("Aucun abonnement actif.")
    subscription.auto_renew = False
    subscription.save(update_fields=["auto_renew", "updated_at"])
    return subscription


def set_auto_renew(user, value: bool) -> Subscription:
    subscription = active_subscription(user)
    if subscription is None:
        raise InvalidTransition("Aucun abonnement actif.")
    subscription.auto_renew = value
    subscription.save(update_fields=["auto_renew", "updated_at"])
    return subscription


def expire_overdue() -> dict:
    """Tâche planifiée : expire les abonnements échus et rappelle ceux qui arrivent à échéance (une seule fois)."""
    now = timezone.now()
    expired = 0
    for subscription in Subscription.objects.select_related("user", "plan").filter(
        status=Subscription.Status.ACTIVE, ends_at__lte=now
    ):
        subscription.status = Subscription.Status.EXPIRED
        subscription.save(update_fields=["status", "updated_at"])
        notify(
            subscription.user,
            NotificationType.BILLING,
            "Abonnement expiré",
            f"Votre formule {subscription.plan.name} est arrivée à échéance. Renouvelez-la pour continuer.",
            "/subscriptions",
        )
        expired += 1
    reminded = 0
    soon = now + timedelta(days=REMINDER_DAYS)
    for subscription in Subscription.objects.select_related("user", "plan").filter(
        status=Subscription.Status.ACTIVE, ends_at__lte=soon, ends_at__gt=now, reminded_at__isnull=True
    ):
        notify(
            subscription.user,
            NotificationType.BILLING,
            "Abonnement bientôt échu",
            f"{subscription.plan.name} se termine le {subscription.ends_at:%d/%m/%Y}.",
            "/subscriptions",
        )
        subscription.reminded_at = now
        subscription.save(update_fields=["reminded_at", "updated_at"])
        reminded += 1
    return {"expired": expired, "reminded": reminded}
