from rest_framework import serializers

from apps.locations.models import Location
from apps.professions.models import Profession, ProfessionCategory

from .models import PortfolioItem, PortfolioMedia


def _absolute(request, field_file):
    if not field_file:
        return None
    return request.build_absolute_uri(field_file.url) if request is not None else field_file.url


class PortfolioMediaSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = PortfolioMedia
        fields = ["id", "media_type", "url", "thumbnail_url", "width", "height", "size_bytes", "caption", "sort_order"]

    def get_url(self, obj) -> str | None:
        return _absolute(self.context.get("request"), obj.file)

    def get_thumbnail_url(self, obj) -> str | None:
        return _absolute(self.context.get("request"), obj.thumbnail)


class PortfolioItemSerializer(serializers.ModelSerializer):
    """Lecture (propriétaire et public). La visibilité est filtrée par la vue appelante."""

    media = PortfolioMediaSerializer(many=True, read_only=True)
    cover_id = serializers.UUIDField(read_only=True)
    profession = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()

    class Meta:
        model = PortfolioItem
        fields = [
            "id",
            "title",
            "description",
            "profession",
            "category",
            "completion_date",
            "location_label",
            "is_featured",
            "visibility_status",
            "sort_order",
            "cover_id",
            "media",
            "created_at",
            "updated_at",
        ]

    def get_profession(self, obj) -> dict | None:
        return {"id": obj.profession_id, "name": obj.profession.name} if obj.profession else None

    def get_category(self, obj) -> dict | None:
        return {"id": obj.category_id, "name": obj.category.name} if obj.category else None

    def get_location_label(self, obj) -> str:
        return obj.location.path_label if obj.location else obj.location_text


class PortfolioItemWriteSerializer(serializers.ModelSerializer):
    profession = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), required=False, allow_null=True
    )
    category = serializers.PrimaryKeyRelatedField(
        queryset=ProfessionCategory.objects.filter(is_active=True), required=False, allow_null=True
    )
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )

    class Meta:
        model = PortfolioItem
        fields = [
            "title",
            "description",
            "profession",
            "category",
            "completion_date",
            "location",
            "location_text",
            "is_featured",
            "visibility_status",
        ]

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Le titre doit comporter au moins 3 caractères.")
        return value

    def validate(self, attrs):
        profession = attrs.get("profession")
        if profession and not attrs.get("category"):
            attrs["category"] = profession.category
        return attrs
