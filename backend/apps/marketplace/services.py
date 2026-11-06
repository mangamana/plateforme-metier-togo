"""Règles métier de la marketplace, toutes vérifiées côté serveur."""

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

from .models import Listing, Reservation

Status = Listing.Status
RStatus = Reservation.Status
EDITABLE_FIELDS = (
    "title",
    "description",
    "category",
    "price",
    "rental_period",
    "condition",
    "location",
    "locality_details",
)
MAX_RENTAL_DAYS = 365
MAX_BOOKING_AHEAD_DAYS = 540


def _clean(data: dict) -> dict:
    data = dict(data)
    if data.get("kind") == Listing.Kind.SALE:
        data["rental_period"] = ""
    elif data.get("kind") == Listing.Kind.RENTAL and not data.get("rental_period"):
        raise ValidationError({"rental_period": ["Indiquez la période de location (jour, semaine ou mois)."]})
    return data


def create_listing(user, data: dict) -> Listing:
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    data = _clean(data)
    return Listing.objects.create(owner=user, slug=unique_slug(data["title"], model=Listing), **data)


def update_listing(listing: Listing, user, data: dict) -> Listing:
    _owned(listing, user)
    if listing.status == Status.CLOSED:
        raise InvalidTransition("Une annonce clôturée ne peut plus être modifiée.")
    data = _clean({**data, "kind": listing.kind})
    for field in EDITABLE_FIELDS:
        if field in data:
            setattr(listing, field, data[field])
    listing.save()
    return listing


def _owned(listing: Listing, user) -> None:
    if listing.owner_id != user.pk:
        raise NotFound("Annonce introuvable.")


def publish(listing: Listing, user) -> Listing:
    _owned(listing, user)
    if listing.suspended_by_admin:
        raise PermissionDenied("Cette annonce a été suspendue par la modération.", code="suspended_by_admin")
    if listing.status not in (Status.DRAFT, Status.CLOSED):
        raise InvalidTransition("Cette annonce ne peut pas être publiée dans cet état.")
    listing.status, listing.published_at = Status.PUBLISHED, timezone.now()
    listing.save(update_fields=["status", "published_at", "updated_at"])
    return listing


def close(listing: Listing, user) -> Listing:
    _owned(listing, user)
    if listing.status not in (Status.PUBLISHED, Status.DRAFT):
        raise InvalidTransition("Cette annonce ne peut pas être clôturée dans cet état.")
    with transaction.atomic():
        listing.status = Status.CLOSED
        listing.save(update_fields=["status", "updated_at"])
        pending = listing.reservations.filter(status=RStatus.PENDING)
        for reservation in pending.select_related("renter"):
            _decide(reservation, RStatus.DECLINED, notify_user=reservation.renter, why="annonce clôturée")
    return listing


def set_cover(listing: Listing, user, upload) -> Listing:
    _owned(listing, user)
    files.replace_image(listing, "cover", upload)
    return listing


def admin_suspend(listing: Listing, admin, note: str = "") -> Listing:
    if listing.status not in (Status.PUBLISHED, Status.SUSPENDED):
        raise InvalidTransition("Cette annonce ne peut pas être suspendue dans cet état.")
    listing.status, listing.suspended_by_admin = Status.SUSPENDED, True
    listing.status_note = (note or "Suspendue par l'administration.")[:255]
    listing.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("listing.suspended_by_admin", target=listing, actor=admin, note=note)
    notify(
        listing.owner,
        NotificationType.MARKETPLACE,
        "Annonce suspendue",
        listing.status_note,
        f"/mes-annonces/{listing.pk}",
    )
    return listing


def admin_restore(listing: Listing, admin) -> Listing:
    if not listing.suspended_by_admin:
        raise InvalidTransition("Cette annonce n'est pas suspendue par la modération.")
    listing.status, listing.suspended_by_admin, listing.status_note = Status.PUBLISHED, False, ""
    listing.save(update_fields=["status", "suspended_by_admin", "status_note", "updated_at"])
    record("listing.restored_by_admin", target=listing, actor=admin)
    return listing


# --------------------------------------------------------------------------
# Réservations de location
# --------------------------------------------------------------------------
def accepted_ranges(listing: Listing) -> list[Reservation]:
    return list(
        listing.reservations.filter(status=RStatus.ACCEPTED, end_date__gte=timezone.localdate()).order_by("start_date")
    )


def _overlaps(listing: Listing, start, end, exclude=None) -> bool:
    queryset = listing.reservations.filter(status=RStatus.ACCEPTED, start_date__lte=end, end_date__gte=start)
    if exclude is not None:
        queryset = queryset.exclude(pk=exclude.pk)
    return queryset.exists()


def reserve(listing: Listing, user, start, end, message: str = "") -> Reservation:
    if listing.kind != Listing.Kind.RENTAL:
        raise ValidationError({"listing": ["Cette annonce n'est pas une location."]})
    if listing.status != Status.PUBLISHED:
        raise NotFound("Annonce introuvable.")
    if listing.owner_id == user.pk:
        raise PermissionDenied("Vous ne pouvez pas réserver votre propre annonce.", code="own_listing")
    if not user.phone_verified:
        raise PermissionDenied("Vérifiez d'abord votre numéro de téléphone.", code="phone_not_verified")
    today = timezone.localdate()
    if start < today:
        raise ValidationError({"start_date": ["La date de début ne peut pas être passée."]})
    if end < start:
        raise ValidationError({"end_date": ["La date de fin doit suivre la date de début."]})
    if (end - start).days + 1 > MAX_RENTAL_DAYS:
        raise ValidationError({"end_date": [f"Une location ne peut pas dépasser {MAX_RENTAL_DAYS} jours."]})
    if start > today + timedelta(days=MAX_BOOKING_AHEAD_DAYS):
        raise ValidationError({"start_date": ["Date trop éloignée."]})
    if _overlaps(listing, start, end):
        raise Conflict("Ces dates ne sont plus disponibles.", code="dates_unavailable")
    if listing.reservations.filter(renter=user, status=RStatus.PENDING, start_date=start, end_date=end).exists():
        raise Conflict("Vous avez déjà demandé ces dates.", code="already_requested")
    reservation = Reservation.objects.create(
        listing=listing, renter=user, start_date=start, end_date=end, message=message.strip()[:500]
    )
    notify(
        listing.owner,
        NotificationType.MARKETPLACE,
        "Nouvelle demande de réservation",
        f"{listing.title} : du {start:%d/%m/%Y} au {end:%d/%m/%Y}",
        "/mes-reservations",
    )
    return reservation


def _decide(reservation: Reservation, status: str, notify_user, why: str = "") -> None:
    reservation.status, reservation.decided_at = status, timezone.now()
    reservation.save(update_fields=["status", "decided_at", "updated_at"])
    label = {"ACCEPTED": "acceptée", "DECLINED": "refusée", "CANCELLED": "annulée"}[status]
    notify(
        notify_user,
        NotificationType.MARKETPLACE,
        f"Réservation {label}",
        f"{reservation.listing.title}" + (f" ({why})" if why else ""),
        "/mes-reservations",
    )


def accept(reservation_id, user) -> Reservation:
    with transaction.atomic():
        reservation = _locked(reservation_id)
        if reservation.listing.owner_id != user.pk:
            raise NotFound("Réservation introuvable.")
        if reservation.status != RStatus.PENDING:
            raise InvalidTransition("Cette réservation n'est plus en attente.")
        if reservation.end_date < timezone.localdate():
            raise InvalidTransition("Les dates de cette réservation sont passées.")
        if _overlaps(reservation.listing, reservation.start_date, reservation.end_date, exclude=reservation):
            raise Conflict("Ces dates chevauchent une réservation déjà acceptée.", code="dates_unavailable")
        try:
            with transaction.atomic():
                _decide(reservation, RStatus.ACCEPTED, notify_user=reservation.renter)
        except IntegrityError as exc:  # filet de sécurité : la contrainte PostgreSQL protège les accès concurrents
            raise Conflict("Ces dates chevauchent une réservation déjà acceptée.", code="dates_unavailable") from exc
    return reservation


def decline(reservation_id, user) -> Reservation:
    with transaction.atomic():
        reservation = _locked(reservation_id)
        if reservation.listing.owner_id != user.pk:
            raise NotFound("Réservation introuvable.")
        if reservation.status != RStatus.PENDING:
            raise InvalidTransition("Cette réservation n'est plus en attente.")
        _decide(reservation, RStatus.DECLINED, notify_user=reservation.renter)
    return reservation


def cancel(reservation_id, user) -> Reservation:
    with transaction.atomic():
        reservation = _locked(reservation_id)
        if reservation.renter_id != user.pk:
            raise NotFound("Réservation introuvable.")
        if reservation.status not in (RStatus.PENDING, RStatus.ACCEPTED):
            raise InvalidTransition("Cette réservation ne peut plus être annulée.")
        if reservation.end_date < timezone.localdate():
            raise InvalidTransition("Cette réservation est terminée.")
        _decide(reservation, RStatus.CANCELLED, notify_user=reservation.listing.owner)
    return reservation


def _locked(reservation_id) -> Reservation:
    reservation = (
        Reservation.objects.select_for_update(of=("self",))
        .select_related("listing__owner", "renter")
        .filter(pk=reservation_id)
        .first()
    )
    if reservation is None:
        raise NotFound("Réservation introuvable.")
    return reservation


# --------------------------------------------------------------------------
# Recherche
# --------------------------------------------------------------------------
def search(params):
    queryset = Listing.objects.filter(status=Status.PUBLISHED).select_related("category", "location", "owner")
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(title__unaccent__icontains=text)
            | Q(description__unaccent__icontains=text)
            | Q(category__name__unaccent__icontains=text)
        )
    if params.get("kind") in Listing.Kind.values:
        queryset = queryset.filter(kind=params["kind"])
    if params.get("category", "").isdigit():
        queryset = queryset.filter(category_id=int(params["category"]))
    if params.get("condition") in Listing.Condition.values:
        queryset = queryset.filter(condition=params["condition"])
    if params.get("region", "").isdigit():
        queryset = queryset.filter(Q(location_id=int(params["region"])) | Q(location__parent_id=int(params["region"])))
    if params.get("price_min", "").isdigit():
        queryset = queryset.filter(price__gte=int(params["price_min"]))
    if params.get("price_max", "").isdigit():
        queryset = queryset.filter(price__lte=int(params["price_max"]))
    ordering = {"price": "price", "-price": "-price"}.get(params.get("ordering", ""), "-published_at")
    return queryset.order_by(ordering, "-created_at")
