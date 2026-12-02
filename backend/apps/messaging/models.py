"""
Messagerie interne. Une conversation relie exactement deux utilisateurs autour d'une demande.

Architecture pensée pour évoluer : `Message.kind` et `MessageAttachment.kind` acceptent déjà
`AUDIO` (messages vocaux, non activés) ; le temps réel (Django Channels) pourra publier les
messages créés par `services.send_message` sans changer le modèle.
"""

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel
from apps.quotes.models import Proposal
from apps.services.models import ServiceRequest


def private_storage():
    return storages["private"]


def _exactly_one_context(fields: tuple[str, ...]) -> Q:
    """Condition « une seule des clés de contexte est renseignée »."""
    condition = Q()
    for chosen in fields:
        combination = Q(**{f"{chosen}__isnull": False})
        for other in fields:
            if other != chosen:
                combination &= Q(**{f"{other}__isnull": True})
        condition |= combination
    return condition


class Conversation(UUIDPrimaryKeyModel, TimeStampedModel):
    # Une conversation est liée soit à une demande de services, soit à une candidature (phase 6).
    request = models.ForeignKey(
        ServiceRequest, on_delete=models.CASCADE, null=True, blank=True, related_name="conversations"
    )
    job_application = models.ForeignKey(
        "jobs.JobApplication", on_delete=models.CASCADE, null=True, blank=True, related_name="conversations"
    )
    listing = models.ForeignKey(
        "marketplace.Listing", on_delete=models.CASCADE, null=True, blank=True, related_name="conversations"
    )
    property = models.ForeignKey(
        "housing.Property", on_delete=models.CASCADE, null=True, blank=True, related_name="conversations"
    )
    post = models.ForeignKey(
        "portfolios.PortfolioItem", on_delete=models.CASCADE, null=True, blank=True, related_name="conversations"
    )
    proposal = models.ForeignKey(Proposal, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    participant_key = models.CharField(max_length=80, editable=False)
    last_message_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "conversation"
        verbose_name_plural = "conversations"
        ordering = ["-last_message_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["request", "participant_key"], name="messaging_one_conversation_per_pair"),
            models.UniqueConstraint(
                fields=["job_application", "participant_key"], name="messaging_one_conversation_per_application_pair"
            ),
            models.UniqueConstraint(
                fields=["listing", "participant_key"], name="messaging_one_conversation_per_listing_pair"
            ),
            models.UniqueConstraint(
                fields=["property", "participant_key"], name="messaging_one_conversation_per_property_pair"
            ),
            models.UniqueConstraint(
                fields=["post", "participant_key"], name="messaging_one_conversation_per_post_pair"
            ),
            models.CheckConstraint(
                condition=_exactly_one_context(("request", "job_application", "listing", "property", "post")),
                name="messaging_exactly_one_context",
            ),
        ]

    def __str__(self) -> str:
        context = self.request_id or self.job_application_id or self.listing_id or self.property_id or self.post_id
        return f"Conversation {self.pk} — {context}"


class ConversationParticipant(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversation_links")
    last_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "participant"
        verbose_name_plural = "participants"
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="messaging_unique_participant")]
        indexes = [models.Index(fields=["user", "conversation"])]

    def __str__(self) -> str:
        return f"{self.user} @ {self.conversation_id}"


class Message(UUIDPrimaryKeyModel):
    class Kind(models.TextChoices):
        TEXT = "TEXT", "Texte"
        AUDIO = "AUDIO", "Message vocal"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=6, choices=Kind.choices, default=Kind.TEXT)
    body = models.TextField("texte", max_length=4000, blank=True)
    is_hidden = models.BooleanField("masqué par la modération", default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "message"
        verbose_name_plural = "messages"
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self) -> str:
        return f"Message {self.pk}"


class MessageAttachment(UUIDPrimaryKeyModel):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(storage=private_storage, upload_to="messages/")
    kind = models.CharField(max_length=10, choices=[("image", "Image"), ("document", "Document"), ("audio", "Audio")])
    original_name = models.CharField(max_length=120)
    content_type = models.CharField(max_length=60)
    size_bytes = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "pièce jointe de message"
        verbose_name_plural = "pièces jointes de messages"


class UserBlock(models.Model):
    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "blocage"
        verbose_name_plural = "blocages"
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="messaging_unique_block"),
            models.CheckConstraint(condition=~Q(blocker=F("blocked")), name="messaging_no_self_block"),
        ]

    def __str__(self) -> str:
        return f"{self.blocker} bloque {self.blocked}"


class UserReport(models.Model):
    """Signalement d'un utilisateur depuis une conversation."""

    class Reason(models.TextChoices):
        HARASSMENT = "HARASSMENT", "Harcèlement ou insultes"
        FRAUD = "FRAUD", "Tentative d'arnaque"
        SPAM = "SPAM", "Messages indésirables"
        INAPPROPRIATE = "INAPPROPRIATE", "Contenu inapproprié"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "À traiter"
        REVIEWED = "REVIEWED", "Traité"
        DISMISSED = "DISMISSED", "Classé sans suite"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reported = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_received")
    conversation = models.ForeignKey(
        Conversation, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports"
    )
    reason = models.CharField("motif", max_length=14, choices=Reason.choices)
    details = models.TextField("précisions", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "signalement d'utilisateur"
        verbose_name_plural = "signalements d'utilisateurs"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "reported", "conversation"],
                condition=Q(status="OPEN"),
                name="messaging_one_open_report",
            ),
            models.CheckConstraint(condition=~Q(reporter=F("reported")), name="messaging_no_self_report"),
        ]

    def __str__(self) -> str:
        return f"{self.get_reason_display()} — {self.reported_id}"
