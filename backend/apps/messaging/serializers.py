from rest_framework import serializers

from .models import Conversation, Message, MessageAttachment, UserBlock, UserReport
from .services import display_name, is_blocked_between, other_participant


class StartConversationSerializer(serializers.Serializer):
    request = serializers.UUIDField(required=False)
    proposal = serializers.UUIDField(required=False, allow_null=True)
    job_application = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if bool(attrs.get("request")) == bool(attrs.get("job_application")):
            raise serializers.ValidationError({"request": ["Indiquez une demande de services OU une candidature."]})
        return attrs


class MessageAttachmentSerializer(serializers.ModelSerializer):
    download_path = serializers.SerializerMethodField()

    class Meta:
        model = MessageAttachment
        fields = ["id", "kind", "original_name", "content_type", "size_bytes", "download_path"]

    def get_download_path(self, obj) -> str:
        return f"/messages/attachments/{obj.pk}/"


class MessageSerializer(serializers.ModelSerializer):
    attachments = MessageAttachmentSerializer(many=True, read_only=True)
    is_mine = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "kind", "body", "is_mine", "is_read", "attachments", "created_at"]

    def get_is_mine(self, obj) -> bool:
        return obj.sender_id == self.context["request"].user.pk

    def get_is_read(self, obj) -> bool:
        """Pour mes messages : lu par l'autre participant (accusé de lecture)."""
        read_at = self.context.get("other_last_read_at")
        return bool(self.get_is_mine(obj) and read_at and obj.created_at <= read_at)


class ConversationSerializer(serializers.ModelSerializer):
    request = serializers.SerializerMethodField()
    other = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    blocked_by_me = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "request",
            "other",
            "last_message",
            "last_message_at",
            "unread_count",
            "blocked_by_me",
            "created_at",
        ]

    def _user(self):
        return self.context["request"].user

    def get_request(self, obj) -> dict:
        if obj.post_id:
            hidden = obj.post.suspended_by_admin
            return {
                "kind": "post",
                "id": str(obj.post_id),
                "title": obj.post.title,
                "status": "SUSPENDED" if hidden else "PUBLISHED",
                "status_label": "Masquée" if hidden else "Publiée",
                "is_mine": obj.post.profile.user_id == self._user().pk,
            }
        if obj.property_id:
            return {
                "kind": "property",
                "id": str(obj.property_id),
                "title": obj.property.title,
                "status": obj.property.status,
                "status_label": obj.property.get_status_display(),
                "is_mine": obj.property.owner_id == self._user().pk,
            }
        if obj.listing_id:
            return {
                "kind": "listing",
                "id": str(obj.listing_id),
                "title": obj.listing.title,
                "status": obj.listing.status,
                "status_label": obj.listing.get_status_display(),
                "is_mine": obj.listing.owner_id == self._user().pk,
            }
        if obj.job_application_id:
            application = obj.job_application
            return {
                "kind": "job_application",
                "id": str(application.pk),
                "opportunity_id": str(application.opportunity_id),
                "title": application.opportunity.title,
                "status": application.status,
                "status_label": application.get_status_display(),
                "is_mine": application.applicant_id == self._user().pk,
            }
        return {
            "kind": "service_request",
            "id": str(obj.request_id),
            "title": obj.request.title,
            "status": obj.request.status,
            "is_mine": obj.request.client_id == self._user().pk,
        }

    def get_other(self, obj) -> dict:
        user = other_participant(obj, self._user())
        profile = getattr(user, "professional_profile", None)
        published = profile is not None and profile.visibility_status == "PUBLISHED"
        return {
            "id": str(user.pk),
            "name": display_name(user),
            "slug": profile.slug if published else None,
            "photo": profile.profile_photo_thumbnail.url if published and profile.profile_photo_thumbnail else None,
        }

    def get_last_message(self, obj) -> dict | None:
        message = obj.messages.filter(is_hidden=False).order_by("-created_at").first()
        if message is None:
            return None
        return {
            "preview": (message.body or "Pièce jointe")[:120],
            "created_at": message.created_at,
            "is_mine": message.sender_id == self._user().pk,
        }

    def get_unread_count(self, obj) -> int:
        return getattr(obj, "unread_count", 0)

    def get_blocked_by_me(self, obj) -> bool:
        other = other_participant(obj, self._user())
        return UserBlock.objects.filter(blocker=self._user(), blocked=other).exists()


class BlockSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    class Meta:
        model = UserBlock
        fields = ["id", "user", "created_at"]

    def get_user(self, obj) -> dict:
        return {"id": str(obj.blocked_id), "name": display_name(obj.blocked)}


class BlockCreateSerializer(serializers.Serializer):
    user = serializers.UUIDField()


class ReportCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserReport
        fields = ["reason", "details"]


def can_send(conversation, user) -> bool:
    return not is_blocked_between(user, other_participant(conversation, user))
