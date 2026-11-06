from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.validators import normalize_phone_number, validate_e164
from apps.locations.models import Location
from apps.profiles.serializers import absolute_url

from .models import OrganizationProfile


class OrganizationSerializer(serializers.ModelSerializer):
    """Lecture et écriture par le propriétaire. Statut de vérification en lecture seule."""

    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    location_label = serializers.SerializerMethodField()
    organization_type_label = serializers.CharField(source="get_organization_type_display", read_only=True)
    verification_status_label = serializers.CharField(source="get_verification_status_display", read_only=True)
    logo_url = serializers.SerializerMethodField()
    cover_image_url = serializers.SerializerMethodField()
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)

    class Meta:
        model = OrganizationProfile
        fields = [
            "id",
            "slug",
            "organization_name",
            "organization_type",
            "organization_type_label",
            "description",
            "logo_url",
            "cover_image_url",
            "phone_number",
            "email",
            "website",
            "address",
            "location",
            "location_label",
            "locality_details",
            "registration_number",
            "verification_status",
            "verification_status_label",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "verification_status", "created_at", "updated_at"]

    def get_location_label(self, obj) -> str:
        return obj.location.path_label if obj.location else obj.locality_details

    def get_logo_url(self, obj) -> str | None:
        return absolute_url(self.context.get("request"), obj.logo)

    def get_cover_image_url(self, obj) -> str | None:
        return absolute_url(self.context.get("request"), obj.cover_image)

    def validate_organization_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Le nom est trop court.")
        return value

    def validate_phone_number(self, value):
        if not value:
            return ""
        value = normalize_phone_number(value)
        try:
            validate_e164(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value
