from rest_framework import serializers

from .models import Review, ReviewReport


def author_label(author) -> str:
    """Prénom et initiale seulement : jamais de coordonnées."""
    first = author.first_name or author.display_name or "Client"
    return f"{first} {author.last_name[0]}." if author.last_name else first


class ReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    request_title = serializers.CharField(source="request.title", read_only=True)
    professional_name = serializers.CharField(source="professional.public_name", read_only=True)
    professional_slug = serializers.CharField(source="professional.slug", read_only=True)
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            "id",
            "request",
            "request_title",
            "author_name",
            "professional_name",
            "professional_slug",
            "rating_overall",
            "rating_quality",
            "rating_timeliness",
            "rating_communication",
            "rating_professionalism",
            "comment",
            "reply",
            "replied_at",
            "is_mine",
            "status",
            "created_at",
        ]
        read_only_fields = fields

    def get_author_name(self, obj) -> str:
        return author_label(obj.author)

    def get_is_mine(self, obj) -> bool:
        user = self.context.get("request") and self.context["request"].user
        return bool(user and user.is_authenticated and obj.author_id == user.pk)


class ReviewCreateSerializer(serializers.ModelSerializer):
    request = serializers.UUIDField()

    class Meta:
        model = Review
        fields = [
            "request",
            "rating_overall",
            "rating_quality",
            "rating_timeliness",
            "rating_communication",
            "rating_professionalism",
            "comment",
        ]

    def validate_comment(self, value):
        return value.strip()


class ReplySerializer(serializers.Serializer):
    reply = serializers.CharField(max_length=1000)


class ReviewReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewReport
        fields = ["reason", "details"]
