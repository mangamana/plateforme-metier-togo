"""
Attribution, retrait et demandes de rôles.

Règles (docs/roles-and-permissions.md) :
- SELF_SERVICE : la demande est approuvée automatiquement (et tracée) ;
- REQUIRES_APPROVAL : la demande reste en attente d'un administrateur (téléphone vérifié requis) ;
- ADMIN_ONLY : jamais demandable ; attribuable uniquement par un administrateur ;
- ADMIN : attribuable uniquement par un super-utilisateur.
Toute modification est inscrite au journal de sécurité.
"""

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from ..exceptions import Conflict
from ..models import Role, RoleRequest, User, UserRole
from ..roles import DEFAULT_ROLE, SUPERUSER_ONLY_ROLES, AssignmentPolicy, RoleCode
from .security_log import Event, log_event


def get_active_role(code: str) -> Role:
    try:
        return Role.objects.get(code=code, is_active=True)
    except Role.DoesNotExist as exc:
        raise NotFound("Ce rôle n'existe pas ou n'est pas disponible.") from exc


def grant_role(user: User, role: Role, *, granted_by: User | None = None, note: str = "", request=None) -> UserRole:
    """Active le rôle (création ou réactivation d'une association retirée)."""
    user_role, created = UserRole.objects.get_or_create(
        user=user, role=role, defaults={"granted_by": granted_by, "note": note}
    )
    if not created:
        if user_role.status == UserRole.Status.ACTIVE:
            return user_role
        user_role.status = UserRole.Status.ACTIVE
        user_role.granted_by = granted_by
        user_role.granted_at = timezone.now()
        user_role.revoked_by = None
        user_role.revoked_at = None
        user_role.note = note
        user_role.save()
    user.clear_role_cache()
    log_event(
        Event.ROLE_GRANTED,
        request=request,
        user=user,
        actor=granted_by,
        role=role.code,
        note=note,
    )
    return user_role


def revoke_role(user: User, role: Role, *, revoked_by: User | None = None, note: str = "", request=None) -> UserRole:
    try:
        user_role = UserRole.objects.get(user=user, role=role, status=UserRole.Status.ACTIVE)
    except UserRole.DoesNotExist as exc:
        raise NotFound("Cet utilisateur ne possède pas ce rôle.") from exc
    user_role.status = UserRole.Status.REVOKED
    user_role.revoked_by = revoked_by
    user_role.revoked_at = timezone.now()
    user_role.note = note
    user_role.save()
    user.clear_role_cache()
    log_event(Event.ROLE_REVOKED, request=request, user=user, actor=revoked_by, role=role.code, note=note)
    return user_role


def grant_default_role(user: User, request=None) -> None:
    grant_role(user, Role.objects.get(code=DEFAULT_ROLE), note="Rôle initial à l'inscription", request=request)


# --------------------------------------------------------------------------
# Demandes de rôle par l'utilisateur
# --------------------------------------------------------------------------
def create_role_request(user: User, role_code: str, reason: str = "", request=None) -> RoleRequest:
    role = get_active_role(role_code)

    if role.assignment_policy == AssignmentPolicy.ADMIN_ONLY:
        log_event(Event.ROLE_REQUEST_DENIED, request=request, user=user, role=role.code)
        raise PermissionDenied("Ce rôle ne peut être attribué que par un administrateur.", code="role_not_requestable")
    if user.has_role(role.code):
        raise Conflict("Vous possédez déjà ce rôle.", code="role_already_active")
    if role.assignment_policy == AssignmentPolicy.REQUIRES_APPROVAL and not user.phone_verified:
        raise PermissionDenied(
            "Vérifiez d'abord votre numéro de téléphone pour demander ce rôle.", code="phone_not_verified"
        )

    try:
        with transaction.atomic():
            role_request = RoleRequest.objects.create(user=user, requested_role=role, reason=reason)
    except IntegrityError as exc:
        raise Conflict("Une demande est déjà en attente pour ce rôle.", code="role_request_pending") from exc

    log_event(Event.ROLE_REQUESTED, request=request, user=user, role=role.code)

    if role.assignment_policy == AssignmentPolicy.SELF_SERVICE:
        with transaction.atomic():
            role_request.status = RoleRequest.Status.APPROVED
            role_request.auto_approved = True
            role_request.reviewed_at = timezone.now()
            role_request.save()
            grant_role(user, role, note="Activation libre", request=request)
    return role_request


def _pending_request_for_update(request_id) -> RoleRequest:
    try:
        return RoleRequest.objects.select_for_update().select_related("user", "requested_role").get(pk=request_id)
    except RoleRequest.DoesNotExist as exc:
        raise NotFound("Demande introuvable.") from exc


def approve_role_request(request_id, reviewer: User, note: str = "", request=None) -> RoleRequest:
    with transaction.atomic():
        role_request = _pending_request_for_update(request_id)
        if role_request.status != RoleRequest.Status.PENDING:
            raise Conflict("Cette demande a déjà été traitée.", code="role_request_already_reviewed")
        if role_request.requested_role.code in SUPERUSER_ONLY_ROLES and not reviewer.is_superuser:
            raise PermissionDenied("Seul un super-administrateur peut attribuer ce rôle.")
        role_request.status = RoleRequest.Status.APPROVED
        role_request.reviewed_by = reviewer
        role_request.reviewed_at = timezone.now()
        role_request.review_note = note
        role_request.save()
        grant_role(role_request.user, role_request.requested_role, granted_by=reviewer, note=note, request=request)
    log_event(
        Event.ROLE_REQUEST_APPROVED,
        request=request,
        user=role_request.user,
        actor=reviewer,
        role=role_request.requested_role.code,
    )
    return role_request


def reject_role_request(request_id, reviewer: User, note: str, request=None) -> RoleRequest:
    if not note.strip():
        raise ValidationError({"review_note": ["Le motif du refus est obligatoire."]})
    with transaction.atomic():
        role_request = _pending_request_for_update(request_id)
        if role_request.status != RoleRequest.Status.PENDING:
            raise Conflict("Cette demande a déjà été traitée.", code="role_request_already_reviewed")
        role_request.status = RoleRequest.Status.REJECTED
        role_request.reviewed_by = reviewer
        role_request.reviewed_at = timezone.now()
        role_request.review_note = note.strip()
        role_request.save()
    log_event(
        Event.ROLE_REQUEST_REJECTED,
        request=request,
        user=role_request.user,
        actor=reviewer,
        role=role_request.requested_role.code,
    )
    return role_request


# --------------------------------------------------------------------------
# Actions administrateur et désactivation par l'utilisateur
# --------------------------------------------------------------------------
def admin_assign_role(target: User, role_code: str, admin: User, note: str = "", request=None) -> UserRole:
    role = get_active_role(role_code)
    if role.code in SUPERUSER_ONLY_ROLES and not admin.is_superuser:
        log_event(Event.ROLE_REQUEST_DENIED, request=request, user=target, actor=admin, role=role.code)
        raise PermissionDenied("Seul un super-administrateur peut attribuer ce rôle.")
    return grant_role(target, role, granted_by=admin, note=note, request=request)


def admin_revoke_role(target: User, role_code: str, admin: User, note: str = "", request=None) -> UserRole:
    role = get_active_role(role_code)
    if target == admin and role.code == RoleCode.ADMIN:
        raise PermissionDenied("Vous ne pouvez pas retirer votre propre rôle d'administrateur.")
    if role.code in SUPERUSER_ONLY_ROLES and not admin.is_superuser:
        raise PermissionDenied("Seul un super-administrateur peut retirer ce rôle.")
    return revoke_role(target, role, revoked_by=admin, note=note, request=request)


def deactivate_own_role(user: User, role_code: str, request=None) -> UserRole:
    role = get_active_role(role_code)
    if role.code == DEFAULT_ROLE or role.assignment_policy != AssignmentPolicy.SELF_SERVICE:
        raise PermissionDenied(
            "Ce rôle ne peut pas être désactivé depuis votre espace. Contactez l'administration.",
            code="role_not_deactivatable",
        )
    return revoke_role(user, role, revoked_by=user, note="Désactivé par l'utilisateur", request=request)
