"""Règles métier de l'aide à domicile."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.validators import normalize_phone_number, validate_e164
from apps.administration.services import record
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.services.exceptions import InvalidTransition

from .models import SERVICES, DomesticOffer

Status = DomesticOffer.Status
SERVICE_CODES = [code for code, _ in SERVICES]
EDITABLE = (
    "provider_type",
    "display_name",
    "services",
    "description",
    "experience_years",
    "availability",
    "expected_pay",
    "pay_period",
    "location",
    "neighborhood",
    "languages",
    "has_whatsapp",
)


def clean_phone(value: str) -> str:
    phone = normalize_phone_number(value)
    try:
        validate_e164(phone)
    except DjangoValidationError as exc:
        raise ValidationError({"contact_phone": ["Numéro invalide. Exemple : 90 12 34 56."]}) from exc
    return phone


def save_offer(user, data: dict) -> DomesticOffer:
    """Crée ou met à jour la fiche de l'utilisateur (une seule fiche par compte)."""
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    offer = DomesticOffer.objects.filter(owner=user).first()
    creating = offer is None
    if creating:
        offer = DomesticOffer(owner=user, status=Status.DRAFT)
    unknown = [s for s in data.get("services", []) if s not in SERVICE_CODES]
    if unknown:
        raise ValidationError({"services": ["Service inconnu."]})
    if data.get("services") is not None and not data["services"]:
        raise ValidationError({"services": ["Choisissez au moins un service."]})
    for field in EDITABLE:
        if field in data:
            setattr(offer, field, data[field])
    phone_changed = False
    if "contact_phone" in data:
        cleaned = clean_phone(data["contact_phone"])
        phone_changed = cleaned != offer.contact_phone
        offer.contact_phone = cleaned
    elif creating:
        offer.contact_phone = user.phone_number  # numéro du compte par défaut (non publié sans consentement)
    if offer.expected_pay is None:
        offer.pay_period = ""
    elif not offer.pay_period:
        raise ValidationError({"pay_period": ["Précisez la période (jour, semaine ou mois)."]})
    if creating:
        if not data.get("services") or not data.get("availability") or not data.get("display_name"):
            raise ValidationError({"services": ["Nom, services et disponibilité sont obligatoires."]})
        offer.display_name = offer.display_name.strip()
    if phone_changed and offer.status in (Status.PUBLISHED, Status.PAUSED):
        offer.phone_consent_at = None  # le numéro a changé : un nouveau consentement est nécessaire
        offer.status = Status.DRAFT
    offer.save()
    return offer


def publish(user, consent: bool) -> DomesticOffer:
    offer = _mine(user)
    if offer.suspended_by_admin:
        raise PermissionDenied("Cette fiche a été suspendue par la modération.", code="suspended_by_admin")
    if not consent:
        raise ValidationError(
            {"consent": ["Vous devez accepter que votre numéro soit visible des membres pour publier votre fiche."]}
        )
    if offer.status not in (Status.DRAFT, Status.PAUSED):
        raise InvalidTransition("Cette fiche ne peut pas être publiée dans cet état.")
    offer.status, offer.phone_consent_at = Status.PUBLISHED, timezone.now()
    offer.save(update_fields=["status", "phone_consent_at", "updated_at"])
    return offer


def pause(user) -> DomesticOffer:
    offer = _mine(user)
    if offer.status != Status.PUBLISHED:
        raise InvalidTransition("Seule une fiche publiée peut être mise en pause.")
    offer.status = Status.PAUSED
    offer.save(update_fields=["status", "updated_at"])
    return offer


def withdraw(user) -> None:
    """Retire la fiche et supprime les données (numéro compris)."""
    _mine(user).delete()


def _mine(user) -> DomesticOffer:
    offer = DomesticOffer.objects.filter(owner=user).first()
    if offer is None:
        raise NotFound("Vous n'avez pas encore de fiche.")
    return offer


def admin_suspend(offer: DomesticOffer, admin, note: str = "") -> DomesticOffer:
    if offer.status not in (Status.PUBLISHED, Status.PAUSED, Status.SUSPENDED):
        raise InvalidTransition("Cette fiche ne peut pas être suspendue dans cet état.")
    offer.status, offer.suspended_by_admin = Status.SUSPENDED, True
    offer.status_note = (note or "Suspendue par l'administration.")[:255]
    offer.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("domestic.suspended_by_admin", target=offer, actor=admin, note=note)
    notify(offer.owner, NotificationType.HOUSING, "Fiche suspendue", offer.status_note, "/mes-offres-domestiques")
    return offer


def admin_restore(offer: DomesticOffer, admin) -> DomesticOffer:
    if not offer.suspended_by_admin:
        raise InvalidTransition("Cette fiche n'est pas suspendue par la modération.")
    offer.status = Status.PUBLISHED if offer.phone_consent_at else Status.DRAFT
    offer.suspended_by_admin, offer.status_note = False, ""
    offer.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("domestic.restored_by_admin", target=offer, actor=admin)
    return offer


def search(params):
    queryset = DomesticOffer.objects.filter(status=Status.PUBLISHED).select_related("location", "owner")
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(display_name__unaccent__icontains=text)
            | Q(description__unaccent__icontains=text)
            | Q(neighborhood__unaccent__icontains=text)
        )
    if params.get("service") in SERVICE_CODES:
        queryset = queryset.filter(services__contains=[params["service"]])
    if params.get("availability") in DomesticOffer.Availability.values:
        queryset = queryset.filter(availability=params["availability"])
    if params.get("type") in DomesticOffer.ProviderType.values:
        queryset = queryset.filter(provider_type=params["type"])
    if params.get("region", "").isdigit():
        region = int(params["region"])
        queryset = queryset.filter(Q(location_id=region) | Q(location__parent_id=region))
    return queryset.order_by("-updated_at")
