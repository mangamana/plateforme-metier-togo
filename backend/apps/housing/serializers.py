from rest_framework import serializers

from apps.locations.models import Location

from .models import Property, PropertyPhoto, VisitRequest


def person_name(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.display_name or "Membre"


class PropertyWriteSerializer(serializers.Serializer):
    offer = serializers.ChoiceField(choices=Property.Offer.choices)
    property_type = serializers.ChoiceField(choices=Property.PropertyType.choices)
    title = serializers.CharField(min_length=5, max_length=140)
    description = serializers.CharField(min_length=20, max_length=4000)
    price = serializers.IntegerField(min_value=0, max_value=5_000_000_000)
    deposit_months = serializers.IntegerField(min_value=0, max_value=24, required=False)
    bedrooms = serializers.IntegerField(min_value=0, max_value=30, required=False)
    bathrooms = serializers.IntegerField(min_value=0, max_value=30, required=False)
    surface_m2 = serializers.IntegerField(min_value=1, max_value=1_000_000, required=False, allow_null=True)
    furnished = serializers.BooleanField(required=False)
    has_water = serializers.BooleanField(required=False)
    has_electricity = serializers.BooleanField(required=False)
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    neighborhood = serializers.CharField(max_length=120, required=False, allow_blank=True)
    address_details = serializers.CharField(max_length=200, required=False, allow_blank=True)
    available_from = serializers.DateField(required=False, allow_null=True)


class PhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = PropertyPhoto
        fields = ["id", "url", "thumbnail_url", "position"]
        read_only_fields = fields

    def _abs(self, field) -> str | None:
        if not field:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(field.url) if request else field.url

    def get_url(self, obj) -> str | None:
        return self._abs(obj.image)

    def get_thumbnail_url(self, obj) -> str | None:
        return self._abs(obj.thumbnail or obj.image)


class PropertySerializer(serializers.ModelSerializer):
    offer_label = serializers.CharField(source="get_offer_display", read_only=True)
    type_label = serializers.CharField(source="get_property_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    location_label = serializers.SerializerMethodField()
    owner = serializers.SerializerMethodField()
    photos = PhotoSerializer(many=True, read_only=True)
    cover_url = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    address_details = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = [
            "id",
            "offer",
            "offer_label",
            "property_type",
            "type_label",
            "title",
            "description",
            "price",
            "deposit_months",
            "bedrooms",
            "bathrooms",
            "surface_m2",
            "furnished",
            "has_water",
            "has_electricity",
            "location",
            "location_label",
            "neighborhood",
            "address_details",
            "available_from",
            "photos",
            "cover_url",
            "status",
            "status_label",
            "status_note",
            "owner",
            "is_mine",
            "published_at",
            "created_at",
        ]
        read_only_fields = fields

    def _mine(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.owner_id == request.user.pk)

    def get_location_label(self, obj) -> str:
        return obj.location.name if obj.location_id else ""

    def get_owner(self, obj) -> dict:
        return {"id": str(obj.owner_id), "name": person_name(obj.owner)}

    def get_cover_url(self, obj) -> str | None:
        first = next(iter(obj.photos.all()), None)
        return PhotoSerializer(first, context=self.context).data["thumbnail_url"] if first else None

    def get_is_mine(self, obj) -> bool:
        return self._mine(obj)

    def get_address_details(self, obj) -> str:
        """L'adresse précise n'est donnée qu'au propriétaire (les visiteurs la reçoivent via leur visite acceptée)."""
        return obj.address_details if self._mine(obj) else ""


class VisitCreateSerializer(serializers.Serializer):
    scheduled_at = serializers.DateTimeField()
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)


class VisitSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    property_title = serializers.CharField(source="property.title", read_only=True)
    property_owner = serializers.SerializerMethodField()
    visitor_name = serializers.SerializerMethodField()
    address_details = serializers.SerializerMethodField()

    class Meta:
        model = VisitRequest
        fields = [
            "id",
            "property",
            "property_title",
            "property_owner",
            "visitor_name",
            "scheduled_at",
            "message",
            "status",
            "status_label",
            "owner_note",
            "address_details",
            "decided_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_property_owner(self, obj) -> str:
        return person_name(obj.property.owner)

    def get_visitor_name(self, obj) -> str:
        return person_name(obj.visitor)

    def get_address_details(self, obj) -> str:
        """Adresse précise : seulement pour une visite acceptée (au visiteur) ou pour le propriétaire."""
        request = self.context.get("request")
        if request is None:
            return ""
        if obj.property.owner_id == request.user.pk or (
            obj.visitor_id == request.user.pk and obj.status == VisitRequest.Status.ACCEPTED
        ):
            return obj.property.address_details
        return ""
