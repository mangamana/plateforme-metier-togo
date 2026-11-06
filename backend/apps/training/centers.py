"""Centres de formation : formateurs rattachés (invitation puis acceptation)."""

from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.accounts.roles import RoleCode
from apps.administration.services import record
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.organizations.models import OrganizationMember, OrganizationProfile
from apps.organizations.services import get_own_organization

Member = OrganizationMember.Status


def own_center(user) -> OrganizationProfile:
    center = get_own_organization(user)
    if center.organization_type != OrganizationProfile.OrganizationType.TRAINING_CENTER:
        raise PermissionDenied("Cette fonction est réservée aux centres de formation.", code="not_a_training_center")
    return center


def invite_trainer(owner, phone_number: str) -> bool:
    """
    Invite un formateur par son numéro. La réponse est identique que le numéro existe ou non : on ne révèle
    pas l'existence d'un compte. Retourne True si une invitation a réellement été créée.
    """
    center = own_center(owner)
    user = User.objects.filter(phone_number=phone_number, is_active=True).first()
    if user is None or user.pk == owner.pk or not user.has_role(RoleCode.TRAINER):
        return False
    with transaction.atomic():
        member, created = OrganizationMember.objects.get_or_create(
            organization=center, user=user, defaults={"invited_by": owner}
        )
        if not created:
            if member.status in (Member.ACTIVE, Member.INVITED):
                return False
            member.status, member.invited_by = Member.INVITED, owner
            member.save(update_fields=["status", "invited_by", "updated_at"])
    notify(
        user,
        NotificationType.TRAINING_UPDATE,
        "Invitation d'un centre de formation",
        f"{center.organization_name} vous invite à rejoindre son équipe de formateurs.",
        "/espace-formateur/invitations",
        {"member": str(member.pk)},
    )
    record("training_center.trainer_invited", target=member, actor=owner)
    return True


def respond_invitation(user, member_id, accept: bool) -> OrganizationMember:
    member = (
        OrganizationMember.objects.filter(pk=member_id, user=user, status=Member.INVITED)
        .select_related("organization")
        .first()
    )
    if member is None:
        raise NotFound("Invitation introuvable.")
    member.status = Member.ACTIVE if accept else Member.DECLINED
    member.save(update_fields=["status", "updated_at"])
    name = f"{user.first_name} {user.last_name}".strip()
    verdict = "accepté" if accept else "refusé"
    notify(
        member.organization.owner,
        NotificationType.TRAINING_UPDATE,
        "Réponse à votre invitation",
        f"{name} a {verdict} de rejoindre {member.organization.organization_name}.",
        "/espace-centre/formateurs",
    )
    return member


def remove_member(owner, member_id) -> None:
    center = own_center(owner)
    member = OrganizationMember.objects.filter(pk=member_id, organization=center).exclude(status=Member.REMOVED).first()
    if member is None:
        raise NotFound("Membre introuvable.")
    from .models import Training

    if Training.objects.filter(
        organization=center,
        trainer=member.user,
        status__in=(Training.Status.PUBLISHED, Training.Status.FULL, Training.Status.IN_PROGRESS),
    ).exists():
        raise ValidationError(
            {"member": ["Ce formateur anime des formations en cours ou publiées : réassignez-les d'abord."]}
        )
    member.status = Member.REMOVED
    member.save(update_fields=["status", "updated_at"])
    record("training_center.trainer_removed", target=member, actor=owner)


def leave_center(user, organization_id) -> None:
    member = OrganizationMember.objects.filter(organization_id=organization_id, user=user, status=Member.ACTIVE).first()
    if member is None:
        raise NotFound("Vous ne faites pas partie de ce centre.")
    from .models import Training

    if Training.objects.filter(
        organization_id=organization_id,
        trainer=user,
        status__in=(Training.Status.PUBLISHED, Training.Status.FULL, Training.Status.IN_PROGRESS),
    ).exists():
        raise ValidationError(
            {"member": ["Vous animez des formations de ce centre : demandez leur réassignation d'abord."]}
        )
    member.status = Member.REMOVED
    member.save(update_fields=["status", "updated_at"])
