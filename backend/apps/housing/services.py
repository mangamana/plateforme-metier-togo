"""Règles métier des logements et des visites, toutes vérifiées côté serveur."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.administration.services import record
from apps.core import files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.profiles.services import unique_slug
from apps.services.exceptions import InvalidTransition

from .models import Property, PropertyPhoto, VisitRequest

Status = Property.Status
VStatus = VisitRequest.Status
MAX_PHOTOS = 8
VISIT_SLOT = timedelta(minutes=45)  # deux visites acceptées d'un même logement ne peuvent pas être plus proches
FIRST_HOUR, LAST_HOUR = 7, 19
MAX_AHEAD_DAYS = 90
EDITABLE_FIELDS = (
    "offer",
    "property_type",
    "title",
    "description",
    "price",
    "deposit_months",
    "bedrooms",
    "bathrooms",
    "surface_m2",
    "furnished",
    "has_water",
    "has_electricity",
    "location",
    "neighborhood",
    "address_details",
    "available_from",
)


def _owned(prop: Property, user) -> None:
    if prop.owner_id != user.pk:
        raise NotFound("Logement introuvable.")


def _normalize(prop: Property) -> None:
    """Un terrain n'a ni chambre ni salle d'eau ; une vente n'a pas de caution."""
    if prop.property_type == Property.PropertyType.LAND:
        prop.bedrooms = prop.bathrooms = 0
        prop.furnished = False
    if prop.offer == Property.Offer.SALE:
        prop.deposit_months = 0


def create_property(user, data: dict) -> Property:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    prop = Property(owner=user, slug=unique_slug(data["title"], model=Property), **data)
    _normalize(prop)
    prop.save()
    return prop


def update_property(prop: Property, user, data: dict) -> Property:
    _owned(prop, user)
    if prop.status == Status.CLOSED:
        raise InvalidTransition("Un logement clôturé ne peut plus être modifié.")
    for field in EDITABLE_FIELDS:
        if field in data:
            setattr(prop, field, data[field])
    _normalize(prop)
    prop.save()
    return prop


def publish(prop: Property, user) -> Property:
    _owned(prop, user)
    if prop.suspended_by_admin:
        raise PermissionDenied("Ce logement a été suspendu par la modération.", code="suspended_by_admin")
    if prop.status not in (Status.DRAFT, Status.CLOSED):
        raise InvalidTransition("Ce logement ne peut pas être publié dans cet état.")
    prop.status, prop.published_at = Status.PUBLISHED, timezone.now()
    prop.save(update_fields=["status", "published_at", "updated_at"])
    return prop


def close(prop: Property, user) -> Property:
    """Logement loué, vendu ou retiré : les demandes de visite en attente sont refusées avec un message."""
    _owned(prop, user)
    if prop.status not in (Status.PUBLISHED, Status.DRAFT):
        raise InvalidTransition("Ce logement ne peut pas être clôturé dans cet état.")
    with transaction.atomic():
        prop.status = Status.CLOSED
        prop.save(update_fields=["status", "updated_at"])
        for visit in prop.visits.filter(status=VStatus.PENDING).select_related("visitor"):
            _decide(visit, VStatus.DECLINED, visit.visitor, "Le logement n'est plus disponible.")
    return prop


def add_photo(prop: Property, user, upload) -> PropertyPhoto:
    _owned(prop, user)
    if prop.photos.count() >= MAX_PHOTOS:
        raise ValidationError({"image": [f"Maximum {MAX_PHOTOS} photos par logement."]})
    photo = PropertyPhoto.objects.create(property=prop, position=prop.photos.count())
    try:
        files.replace_image(photo, "image", upload, thumbnail_field="thumbnail")
    except Exception:
        photo.delete()
        raise
    return photo


def remove_photo(prop: Property, user, photo_id) -> None:
    _owned(prop, user)
    photo = prop.photos.filter(pk=photo_id).first()
    if photo is None:
        raise NotFound("Photo introuvable.")
    files.clear_image(photo, "image", "thumbnail")
    photo.delete()


def admin_suspend(prop: Property, admin, note: str = "") -> Property:
    if prop.status not in (Status.PUBLISHED, Status.SUSPENDED):
        raise InvalidTransition("Ce logement ne peut pas être suspendu dans cet état.")
    prop.status, prop.suspended_by_admin = Status.SUSPENDED, True
    prop.status_note = (note or "Suspendu par l'administration.")[:255]
    prop.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("property.suspended_by_admin", target=prop, actor=admin, note=note)
    notify(prop.owner, NotificationType.HOUSING, "Logement suspendu", prop.status_note, "/mes-logements")
    return prop


def admin_restore(prop: Property, admin) -> Property:
    if not prop.suspended_by_admin:
        raise InvalidTransition("Ce logement n'est pas suspendu par la modération.")
    prop.status, prop.suspended_by_admin, prop.status_note = Status.PUBLISHED, False, ""
    prop.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("property.restored_by_admin", target=prop, actor=admin)
    return prop


# --------------------------------------------------------------------------
# Visites
# --------------------------------------------------------------------------
def _slot_taken(prop: Property, when, exclude=None) -> bool:
    queryset = prop.visits.filter(
        status=VStatus.ACCEPTED, scheduled_at__gt=when - VISIT_SLOT, scheduled_at__lt=when + VISIT_SLOT
    )
    if exclude is not None:
        queryset = queryset.exclude(pk=exclude.pk)
    return queryset.exists()


def request_visit(prop: Property, user, when, message: str = "") -> VisitRequest:
    if prop.status != Status.PUBLISHED:
        raise NotFound("Logement introuvable.")
    if prop.owner_id == user.pk:
        raise PermissionDenied("Vous ne pouvez pas visiter votre propre logement.", code="own_property")
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    now = timezone.now()
    if when < now + timedelta(hours=1):
        raise ValidationError({"scheduled_at": ["Choisissez une date au moins une heure à l'avance."]})
    if when > now + timedelta(days=MAX_AHEAD_DAYS):
        raise ValidationError({"scheduled_at": ["Date trop éloignée."]})
    local = timezone.localtime(when)
    if not FIRST_HOUR <= local.hour < LAST_HOUR:
        raise ValidationError({"scheduled_at": [f"Les visites ont lieu entre {FIRST_HOUR} h et {LAST_HOUR} h."]})
    if _slot_taken(prop, when):
        raise Conflict("Ce créneau est déjà pris. Choisissez une autre heure.", code="slot_unavailable")
    try:
        with transaction.atomic():
            visit = VisitRequest.objects.create(
                property=prop, visitor=user, scheduled_at=when, message=message.strip()[:500]
            )
    except IntegrityError as exc:
        raise Conflict("Vous avez déjà une demande de visite pour ce logement.", code="already_requested") from exc
    notify(
        prop.owner,
        NotificationType.HOUSING,
        "Nouvelle demande de visite",
        f"{prop.title} : le {local:%d/%m/%Y à %H:%M}",
        "/mes-logements",
    )
    return visit


def _decide(visit: VisitRequest, status: str, notify_user, note: str = "") -> None:
    visit.status, visit.decided_at, visit.owner_note = status, timezone.now(), note[:300]
    visit.save(update_fields=["status", "decided_at", "owner_note", "updated_at"])
    label = {"ACCEPTED": "acceptée", "DECLINED": "refusée", "CANCELLED": "annulée"}[status]
    local = timezone.localtime(visit.scheduled_at)
    notify(
        notify_user,
        NotificationType.HOUSING,
        f"Visite {label}",
        f"{visit.property.title} : {local:%d/%m/%Y à %H:%M}" + (f" — {note}" if note else ""),
        "/mes-visites",
    )


def _locked(visit_id) -> VisitRequest:
    visit = (
        VisitRequest.objects.select_for_update(of=("self",))
        .select_related("property__owner", "visitor")
        .filter(pk=visit_id)
        .first()
    )
    if visit is None:
        raise NotFound("Visite introuvable.")
    return visit


def accept_visit(visit_id, user, note: str = "") -> VisitRequest:
    with transaction.atomic():
        visit = _locked(visit_id)
        if visit.property.owner_id != user.pk:
            raise NotFound("Visite introuvable.")
        if visit.status != VStatus.PENDING:
            raise InvalidTransition("Cette demande n'est plus en attente.")
        if visit.scheduled_at < timezone.now():
            raise InvalidTransition("Cette date est passée.")
        if _slot_taken(visit.property, visit.scheduled_at, exclude=visit):
            raise Conflict("Vous avez déjà accepté une visite à cette heure.", code="slot_unavailable")
        _decide(visit, VStatus.ACCEPTED, visit.visitor, note)
    return visit


def decline_visit(visit_id, user, note: str = "") -> VisitRequest:
    with transaction.atomic():
        visit = _locked(visit_id)
        if visit.property.owner_id != user.pk:
            raise NotFound("Visite introuvable.")
        if visit.status != VStatus.PENDING:
            raise InvalidTransition("Cette demande n'est plus en attente.")
        _decide(visit, VStatus.DECLINED, visit.visitor, note)
    return visit


def cancel_visit(visit_id, user) -> VisitRequest:
    with transaction.atomic():
        visit = _locked(visit_id)
        if visit.visitor_id != user.pk:
            raise NotFound("Visite introuvable.")
        if visit.status not in (VStatus.PENDING, VStatus.ACCEPTED):
            raise InvalidTransition("Cette visite ne peut plus être annulée.")
        if visit.scheduled_at < timezone.now():
            raise InvalidTransition("Cette visite est passée.")
        _decide(visit, VStatus.CANCELLED, visit.property.owner)
    return visit


# --------------------------------------------------------------------------
# Recherche
# --------------------------------------------------------------------------
def search(params):
    queryset = Property.objects.filter(status=Status.PUBLISHED).select_related("location", "owner")
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(title__unaccent__icontains=text)
            | Q(description__unaccent__icontains=text)
            | Q(neighborhood__unaccent__icontains=text)
        )
    if params.get("offer") in Property.Offer.values:
        queryset = queryset.filter(offer=params["offer"])
    if params.get("type") in Property.PropertyType.values:
        queryset = queryset.filter(property_type=params["type"])
    if params.get("region", "").isdigit():
        region = int(params["region"])
        queryset = queryset.filter(Q(location_id=region) | Q(location__parent_id=region))
    for name, lookup in (("price_min", "price__gte"), ("price_max", "price__lte"), ("bedrooms_min", "bedrooms__gte")):
        if params.get(name, "").isdigit():
            queryset = queryset.filter(**{lookup: int(params[name])})
    if params.get("furnished") in ("true", "1"):
        queryset = queryset.filter(furnished=True)
    ordering = {"price": "price", "-price": "-price"}.get(params.get("ordering", ""), "-published_at")
    return queryset.order_by(ordering, "-created_at")
