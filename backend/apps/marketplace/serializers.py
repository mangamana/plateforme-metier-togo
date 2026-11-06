from rest_framework import serializers

from apps.locations.models import Location
from apps.professions.models import ProfessionCategory

from .models import Listing, Reservation


def owner_name(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.display_name or "Membre"


class ListingWriteSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Listing.Kind.choices)
    title = serializers.CharField(min_length=5, max_length=140)
    description = serializers.CharField(min_length=20, max_length=4000)
    category = serializers.PrimaryKeyRelatedField(queryset=ProfessionCategory.objects.all())
    price = serializers.IntegerField(min_value=0, max_value=500_000_000)
    rental_period = serializers.ChoiceField(choices=Listing.Period.choices, required=False, allow_blank=True)
    condition = serializers.ChoiceField(choices=Listing.Condition.choices, default=Listing.Condition.GOOD)
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    locality_details = serializers.CharField(max_length=120, required=False, allow_blank=True)


class ListingSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    period_label = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True)
    location_label = serializers.SerializerMethodField()
    owner = serializers.SerializerMethodField()
    cover_url = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id",
            "kind",
            "kind_label",
            "title",
            "description",
            "category",
            "category_name",
            "price",
            "rental_period",
            "period_label",
            "condition",
            "condition_label",
            "location",
            "location_label",
            "locality_details",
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

    def get_period_label(self, obj) -> str:
        return obj.get_rental_period_display() if obj.rental_period else ""

    def get_location_label(self, obj) -> str:
        return obj.location.name if obj.location_id else ""

    def get_owner(self, obj) -> dict:
        return {"id": str(obj.owner_id), "name": owner_name(obj.owner)}

    def get_cover_url(self, obj) -> str | None:
        if not obj.cover:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.cover.url) if request else obj.cover.url

    def get_is_mine(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.owner_id == request.user.pk)


class ReservationCreateSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)


class ReservationSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    listing_title = serializers.CharField(source="listing.title", read_only=True)
    listing_owner = serializers.SerializerMethodField()
    renter_name = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = [
            "id",
            "listing",
            "listing_title",
            "listing_owner",
            "renter_name",
            "start_date",
            "end_date",
            "message",
            "status",
            "status_label",
            "decided_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_listing_owner(self, obj) -> str:
        return owner_name(obj.listing.owner)

    def get_renter_name(self, obj) -> str:
        return owner_name(obj.renter)
