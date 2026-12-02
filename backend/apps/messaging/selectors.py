from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce

from .models import Conversation, ConversationParticipant, Message


def unread_messages(user):
    """Messages reçus et non lus par l'utilisateur (toutes conversations)."""
    return (
        Message.objects.filter(
            Q(conversation__participants__user=user),
            Q(conversation__participants__last_read_at__isnull=True)
            | Q(created_at__gt=F("conversation__participants__last_read_at")),
            is_hidden=False,
        )
        .exclude(sender=user)
        .distinct()
    )


def conversations_for(user):
    """Conversations de l'utilisateur, avec le nombre de messages non lus."""
    last_read = ConversationParticipant.objects.filter(conversation=OuterRef("conversation_id"), user=user).values(
        "last_read_at"
    )[:1]
    unread = (
        Message.objects.filter(conversation=OuterRef("pk"), is_hidden=False)
        .exclude(sender=user)
        .annotate(last_read=Subquery(last_read))
        .filter(Q(last_read__isnull=True) | Q(created_at__gt=F("last_read")))
        .order_by()
        .values("conversation")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return (
        Conversation.objects.filter(participants__user=user)
        .select_related("request", "job_application__opportunity", "listing", "property", "post__profile")
        .prefetch_related("participants__user__professional_profile")
        .annotate(unread_count=Coalesce(Subquery(unread, output_field=IntegerField()), 0))
        .order_by(F("last_message_at").desc(nulls_last=True), "-created_at")
    )
