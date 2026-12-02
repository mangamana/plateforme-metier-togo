"""
Règles de la messagerie : ouverture d'une conversation, envoi, lecture, blocage, signalement.

Une conversation relie EXACTEMENT deux utilisateurs autour d'une demande. Elle ne peut être
ouverte que par le client (depuis une proposition reçue) ou par un professionnel autorisé à
voir la demande. Un blocage, dans un sens ou dans l'autre, interdit tout nouvel échange.
"""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.exceptions import Conflict
from apps.accounts.models import User
from apps.accounts.roles import RoleCode
from apps.core import files
from apps.notifications import services as notifications
from apps.notifications.models import NotificationType
from apps.quotes.models import Proposal
from apps.services import services as request_services
from apps.services.models import ServiceRequest

from .models import Conversation, ConversationParticipant, Message, MessageAttachment, UserBlock, UserReport

MAX_BODY_LENGTH = 4000
BLOCKED_MESSAGE = "Vous ne pouvez pas échanger avec cet utilisateur."


def participant_key(first, second) -> str:
    return ":".join(sorted([str(first.pk), str(second.pk)]))


def is_blocked_between(first, second) -> bool:
    return UserBlock.objects.filter(Q(blocker=first, blocked=second) | Q(blocker=second, blocked=first)).exists()


def other_participant(conversation: Conversation, user) -> User:
    link = next((p for p in conversation.participants.all() if p.user_id != user.pk), None)
    if link is None:
        raise NotFound("Conversation introuvable.")
    return link.user


# --------------------------------------------------------------------------
# Ouverture
# --------------------------------------------------------------------------
def _counterpart(user, request: ServiceRequest, proposal: Proposal | None) -> User:
    if request.client_id == user.pk:
        if proposal is None or proposal.request_id != request.pk:
            raise ValidationError({"proposal": ["Choisissez la proposition du professionnel à contacter."]})
        return proposal.professional.user
    if not user.has_role(RoleCode.PROFESSIONAL):
        raise PermissionDenied(
            "Le rôle « Professionnel » est nécessaire pour contacter le client.", code="role_required"
        )
    profile = getattr(user, "professional_profile", None)
    already_involved = request.proposals.filter(professional__user=user).exists() or request_services.is_provider(
        user, request
    )
    if request.status != ServiceRequest.Status.PUBLISHED and not already_involved:
        raise PermissionDenied("Cette demande n'accepte plus de nouveaux échanges.", code="request_closed")
    if profile is None and not already_involved:
        raise PermissionDenied("Créez d'abord votre profil professionnel.", code="profile_required")
    return request.client


def start_conversation(user, request_id, proposal_id=None) -> tuple[Conversation, bool]:
    request = get_object_or_404(ServiceRequest.objects.select_related("client"), pk=request_id)
    if not request_services.can_view_request(user, request):
        raise NotFound("Demande introuvable.")
    proposal = None
    if proposal_id:
        proposal = get_object_or_404(
            Proposal.objects.select_related("professional__user"), pk=proposal_id, request=request
        )
    other = _counterpart(user, request, proposal)
    if other.pk == user.pk:
        raise PermissionDenied("Vous ne pouvez pas écrire à vous-même.")
    if is_blocked_between(user, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    key = participant_key(user, other)
    existing = Conversation.objects.filter(request=request, participant_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(request=request, proposal=proposal, participant_key=key)
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conversation, user=user),
                    ConversationParticipant(conversation=conversation, user=other),
                ]
            )
    except IntegrityError:  # ouverture simultanée par les deux parties
        return Conversation.objects.get(request=request, participant_key=key), False
    return conversation, True


def start_application_conversation(user, application_id) -> tuple[Conversation, bool]:
    """Conversation entre un candidat et le recruteur autour d'une candidature (réservée à ces deux personnes)."""
    from apps.jobs import services as job_services
    from apps.jobs.models import JobApplication

    application = get_object_or_404(
        JobApplication.objects.select_related("opportunity__owner", "opportunity__organization__owner", "applicant"),
        pk=application_id,
    )
    opportunity = application.opportunity
    if application.applicant_id == user.pk:
        other = opportunity.owner
    elif job_services.can_manage(user, opportunity):
        other = application.applicant
    else:
        raise NotFound("Candidature introuvable.")
    if application.status == JobApplication.Status.WITHDRAWN:
        raise PermissionDenied("Cette candidature a été retirée.", code="application_withdrawn")
    if other.pk == user.pk:
        raise PermissionDenied("Vous ne pouvez pas écrire à vous-même.")
    if is_blocked_between(user, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    key = participant_key(user, other)
    existing = Conversation.objects.filter(job_application=application, participant_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(job_application=application, participant_key=key)
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conversation, user=user),
                    ConversationParticipant(conversation=conversation, user=other),
                ]
            )
    except IntegrityError:
        return Conversation.objects.get(job_application=application, participant_key=key), False
    return conversation, True


def start_listing_conversation(user, listing) -> tuple[Conversation, bool]:
    """Conversation entre un visiteur et le propriétaire d'une annonce de la marketplace."""
    from apps.marketplace.models import Listing

    other = listing.owner
    if other.pk == user.pk:
        raise PermissionDenied("Vous ne pouvez pas vous écrire à vous-même.", code="own_listing")
    if listing.status != Listing.Status.PUBLISHED:
        raise NotFound("Annonce introuvable.")
    if is_blocked_between(user, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    key = participant_key(user, other)
    existing = Conversation.objects.filter(listing=listing, participant_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(listing=listing, participant_key=key)
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conversation, user=user),
                    ConversationParticipant(conversation=conversation, user=other),
                ]
            )
    except IntegrityError:
        return Conversation.objects.get(listing=listing, participant_key=key), False
    return conversation, True


AUDIO_FORMATS = {"webm": "webm", "ogg": "ogg", "oga": "ogg", "mp3": "mp3", "m4a": "m4a", "wav": "wav"}
AUDIO_CONTENT_TYPES = {
    "webm": "audio/webm",
    "ogg": "audio/ogg",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
}


def detect_audio(head: bytes) -> str | None:
    """Format audio réel d'après les premiers octets (jamais d'après l'extension seule)."""
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if head.startswith(b"OggS"):
        return "ogg"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if head[4:8] == b"ftyp":
        return "m4a"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    return None


def send_audio_message(conversation: Conversation, sender, upload) -> Message:
    """Message vocal : fichier audio validé (extension, signature, taille), stocké en privé."""
    from pathlib import PurePath

    other = other_participant(conversation, sender)
    if is_blocked_between(sender, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    if upload is None:
        raise ValidationError({"audio": ["Aucun enregistrement reçu."]})
    extension = PurePath(upload.name or "").suffix.lower().lstrip(".")
    if extension not in AUDIO_FORMATS:
        raise ValidationError({"audio": ["Format audio non autorisé (WebM, OGG, MP3, M4A ou WAV)."]})
    limit = settings.AUDIO_MAX_MB
    if upload.size == 0:
        raise ValidationError({"audio": ["L'enregistrement est vide."]})
    if upload.size > limit * 1024 * 1024:
        raise ValidationError({"audio": [f"Enregistrement trop volumineux (maximum {limit} Mo)."]})
    upload.seek(0)
    real = detect_audio(upload.read(16))
    upload.seek(0)
    if real is None or real != AUDIO_FORMATS[extension]:
        raise ValidationError({"audio": ["Le contenu du fichier ne correspond pas à un enregistrement audio valide."]})
    with transaction.atomic():
        message = Message.objects.create(conversation=conversation, sender=sender, kind=Message.Kind.AUDIO)
        attachment = MessageAttachment(
            message=message,
            kind="audio",
            original_name="message-vocal." + real,
            content_type=AUDIO_CONTENT_TYPES[real],
            size_bytes=upload.size,
        )
        attachment.file.save(files.random_name(real), upload, save=False)
        attachment.save()
        now = timezone.now()
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now)
        ConversationParticipant.objects.filter(conversation=conversation, user=sender).update(last_read_at=now)
    notifications.notify(
        other,
        NotificationType.MESSAGE_RECEIVED,
        f"Message vocal de {display_name(sender)}",
        "Message vocal",
        f"/messages/{conversation.pk}",
        {"conversation": str(conversation.pk)},
        collapse_key=f"conversation:{conversation.pk}",
    )
    return message


def start_property_conversation(user, prop) -> tuple[Conversation, bool]:
    """Conversation entre un visiteur intéressé et le propriétaire d'un logement publié."""
    from apps.housing.models import Property

    other = prop.owner
    if other.pk == user.pk:
        raise PermissionDenied("Vous ne pouvez pas vous écrire à vous-même.", code="own_property")
    if prop.status != Property.Status.PUBLISHED:
        raise NotFound("Logement introuvable.")
    if is_blocked_between(user, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    key = participant_key(user, other)
    existing = Conversation.objects.filter(property=prop, participant_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(property=prop, participant_key=key)
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conversation, user=user),
                    ConversationParticipant(conversation=conversation, user=other),
                ]
            )
    except IntegrityError:
        return Conversation.objects.get(property=prop, participant_key=key), False
    return conversation, True


def start_post_conversation(user, post) -> tuple[Conversation, bool]:
    """Conversation entre un visiteur et l'artisan, à propos d'une publication visible du fil."""
    other = post.profile.user
    if other.pk == user.pk:
        raise PermissionDenied("Vous ne pouvez pas vous écrire à vous-même.", code="own_post")
    if is_blocked_between(user, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    key = participant_key(user, other)
    existing = Conversation.objects.filter(post=post, participant_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(post=post, participant_key=key)
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conversation, user=user),
                    ConversationParticipant(conversation=conversation, user=other),
                ]
            )
    except IntegrityError:
        return Conversation.objects.get(post=post, participant_key=key), False
    return conversation, True


def get_conversation(user, conversation_id) -> Conversation:
    """Conversation dont l'utilisateur est participant ; sinon 404 (pas de fuite d'existence)."""
    return get_object_or_404(
        Conversation.objects.select_related(
            "request", "job_application__opportunity", "listing", "property", "post__profile"
        ).prefetch_related("participants__user"),
        pk=conversation_id,
        participants__user=user,
    )


# --------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------
def send_message(conversation: Conversation, sender, body: str, uploads=()) -> Message:
    other = other_participant(conversation, sender)
    if is_blocked_between(sender, other):
        raise PermissionDenied(BLOCKED_MESSAGE, code="user_blocked")
    body = (body or "").strip()
    uploads = list(uploads)
    if not body and not uploads:
        raise ValidationError({"body": ["Écrivez un message ou joignez un fichier."]})
    if len(body) > MAX_BODY_LENGTH:
        raise ValidationError({"body": [f"Message trop long ({MAX_BODY_LENGTH} caractères maximum)."]})
    if len(uploads) > settings.MESSAGE_MAX_ATTACHMENTS:
        raise ValidationError({"files": [f"Maximum {settings.MESSAGE_MAX_ATTACHMENTS} fichiers par message."]})
    prepared = [files.prepare_attachment(upload, settings.MESSAGE_ATTACHMENT_MAX_MB) for upload in uploads]

    with transaction.atomic():
        message = Message.objects.create(conversation=conversation, sender=sender, body=body)
        for stored in prepared:
            attachment = MessageAttachment(
                message=message,
                kind=stored.kind,
                original_name=stored.original_name,
                content_type=stored.content_type,
                size_bytes=stored.size,
            )
            attachment.file.save(files.random_name(stored.extension), stored.content, save=False)
            attachment.save()
        now = timezone.now()
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now)
        ConversationParticipant.objects.filter(conversation=conversation, user=sender).update(last_read_at=now)

    preview = body or "Pièce jointe"
    notifications.notify(
        other,
        NotificationType.MESSAGE_RECEIVED,
        f"Nouveau message de {display_name(sender)}",
        preview[:120],
        f"/messages/{conversation.pk}",
        {"conversation": str(conversation.pk)},
        collapse_key=f"conversation:{conversation.pk}",
    )
    return message


def display_name(user) -> str:
    profile = getattr(user, "professional_profile", None)
    if profile is not None and profile.visibility_status == "PUBLISHED":
        return profile.public_name
    first = user.first_name or user.display_name or "Utilisateur"
    return f"{first} {user.last_name[0]}." if user.last_name else first


def mark_read(conversation: Conversation, user) -> None:
    ConversationParticipant.objects.filter(conversation=conversation, user=user).update(last_read_at=timezone.now())


# --------------------------------------------------------------------------
# Blocage et signalement
# --------------------------------------------------------------------------
def block_user(user, target_id) -> UserBlock:
    target = get_object_or_404(User, pk=target_id, is_active=True)
    if target.pk == user.pk:
        raise ValidationError({"user": ["Vous ne pouvez pas vous bloquer vous-même."]})
    block, _ = UserBlock.objects.get_or_create(blocker=user, blocked=target)
    return block


def unblock_user(user, target_id) -> None:
    deleted, _ = UserBlock.objects.filter(blocker=user, blocked_id=target_id).delete()
    if not deleted:
        raise NotFound("Ce blocage n'existe pas.")


def report_user(reporter, conversation: Conversation, reason: str, details: str = "") -> UserReport:
    reported = other_participant(conversation, reporter)
    try:
        with transaction.atomic():
            return UserReport.objects.create(
                reporter=reporter, reported=reported, conversation=conversation, reason=reason, details=details
            )
    except IntegrityError as exc:
        raise Conflict(
            "Vous avez déjà signalé cet utilisateur dans cette conversation.", code="already_reported"
        ) from exc
