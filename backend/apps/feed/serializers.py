from rest_framework import serializers

from apps.portfolios.models import PortfolioItem
from apps.portfolios.serializers import PortfolioMediaSerializer


class CommentSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    body = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    author_name = serializers.SerializerMethodField()
    is_author = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    def get_author_name(self, obj) -> str:
        """Prénom et initiale seulement : jamais le téléphone."""
        user = obj.author
        return user.display_name or f"{user.first_name} {user.last_name[:1]}.".strip()

    def get_is_author(self, obj) -> bool:
        """Le commentaire vient-il de l'artisan lui-même ?"""
        return obj.author_id == obj.item.profile.user_id

    def get_can_delete(self, obj) -> bool:
        user = getattr(self.context.get("request"), "user", None)
        return bool(user and user.is_authenticated and user.pk in (obj.author_id, obj.item.profile.user_id))


class ArtistSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()
    title = serializers.CharField(allow_blank=True)
    bio = serializers.CharField(allow_blank=True)
    photo_url = serializers.CharField(allow_null=True)
    region = serializers.CharField(allow_blank=True)
    whatsapp = serializers.CharField(allow_blank=True)
    followers = serializers.IntegerField()
    following = serializers.IntegerField()
    likes = serializers.IntegerField()
    posts_count = serializers.IntegerField()
    is_followed = serializers.BooleanField()
    is_me = serializers.BooleanField()


class PostSerializer(serializers.ModelSerializer):
    media = PortfolioMediaSerializer(many=True, read_only=True)
    caption = serializers.CharField(source="description", read_only=True)
    author = serializers.SerializerMethodField()
    profession = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    likes_count = serializers.IntegerField(read_only=True, default=0)
    saves_count = serializers.IntegerField(read_only=True, default=0)
    comments_count = serializers.IntegerField(read_only=True, default=0)
    liked = serializers.SerializerMethodField()
    saved = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = PortfolioItem
        fields = [
            "id",
            "title",
            "caption",
            "author",
            "profession",
            "location_label",
            "media",
            "likes_count",
            "saves_count",
            "comments_count",
            "liked",
            "saved",
            "is_mine",
            "status",
            "created_at",
        ]

    def _user(self):
        request = self.context.get("request")
        return getattr(request, "user", None)

    def get_author(self, obj) -> dict:
        """Ce que le public voit de l'artisan : jamais de téléphone ni d'adresse."""
        profile = obj.profile
        request = self.context.get("request")
        photo = profile.profile_photo_thumbnail or profile.profile_photo
        return {
            "slug": profile.slug,
            "name": profile.public_name,
            "title": profile.professional_title,
            "photo_url": request.build_absolute_uri(photo.url) if photo and request else None,
            "region": profile.region.name if profile.region_id else "",
            "followed": bool(getattr(obj, "followed_by_me", False)),
        }

    def get_profession(self, obj) -> dict | None:
        return {"id": obj.profession_id, "name": obj.profession.name} if obj.profession else None

    def get_location_label(self, obj) -> str:
        return obj.location_text or (obj.location.path_label if obj.location else "")

    def get_liked(self, obj) -> bool:
        return bool(getattr(obj, "liked_by_me", False))

    def get_saved(self, obj) -> bool:
        return bool(getattr(obj, "saved_by_me", False))

    def get_is_mine(self, obj) -> bool:
        user = self._user()
        return bool(user and user.is_authenticated and obj.profile.user_id == user.pk)

    def get_status(self, obj) -> str:
        """Utile au propriétaire dans « Mes publications » ; le public ne reçoit que des publications visibles."""
        if obj.suspended_by_admin:
            return "SUSPENDED"
        return "PUBLISHED" if obj.visibility_status == PortfolioItem.Visibility.PUBLIC else "PRIVATE"
