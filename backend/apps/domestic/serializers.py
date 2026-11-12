from rest_framework import serializers

from apps.locations.models import Location

from .models import SERVICES, DomesticOffer


class OfferWriteSerializer(serializers.Serializer):
    provider_type = serializers.ChoiceField(choices=DomesticOffer.ProviderType.choices, default="PERSON")
    display_name = serializers.CharField(min_length=2, max_length=100)
    services = serializers.ListField(child=serializers.ChoiceField(choices=SERVICES), min_length=1, max_length=9)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    experience_years = serializers.IntegerField(min_value=0, max_value=60, required=False)
    availability = serializers.ChoiceField(choices=DomesticOffer.Availability.choices)
    expected_pay = serializers.IntegerField(min_value=0, max_value=10_000_000, required=False, allow_null=True)
    pay_period = serializers.ChoiceField(choices=DomesticOffer.PayPeriod.choices, required=False, allow_blank=True)
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    neighborhood = serializers.CharField(max_length=120, required=False, allow_blank=True)
    languages = serializers.CharField(max_length=120, required=False, allow_blank=True)
    contact_phone = serializers.CharField(max_length=20, required=False)
    has_whatsapp = serializers.BooleanField(required=False)


def mask(phone: str) -> str:
    return f"{phone[:4]} •• •• {phone[-2:]}" if len(phone) > 6 else "••••"


class OfferSerializer(serializers.ModelSerializer):
    provider_label = serializers.CharField(source="get_provider_type_display", read_only=True)
    availability_label = serializers.CharField(source="get_availability_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    pay_label = serializers.SerializerMethodField()
    service_labels = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    contact_phone = serializers.SerializerMethodField()
    phone_hint = serializers.SerializerMethodField()
    phone_visible = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = DomesticOffer
        fields = [
            "id",
            "provider_type",
            "provider_label",
            "display_name",
            "services",
            "service_labels",
            "description",
            "experience_years",
            "availability",
            "availability_label",
            "expected_pay",
            "pay_period",
            "pay_label",
            "location",
            "location_label",
            "neighborhood",
            "languages",
            "has_whatsapp",
            "contact_phone",
            "phone_hint",
            "phone_visible",
            "status",
            "status_label",
            "status_note",
            "is_mine",
            "created_at",
        ]
        read_only_fields = fields

    def _user(self):
        request = self.context.get("request")
        return request.user if request is not None and request.user.is_authenticated else None

    def _mine(self, obj) -> bool:
        user = self._user()
        return bool(user and obj.owner_id == user.pk)

    def _can_see_phone(self, obj) -> bool:
        user = self._user()
        return bool(user and (obj.owner_id == user.pk or user.phone_verified))

    def get_pay_label(self, obj) -> str:
        return (
            f"{obj.expected_pay:,} FCFA {obj.get_pay_period_display()}".replace(",", " ")
            if obj.expected_pay is not None
            else ""
        )

    def get_service_labels(self, obj) -> list[str]:
        labels = dict(SERVICES)
        return [labels.get(code, code) for code in obj.services]

    def get_location_label(self, obj) -> str:
        return obj.location.name if obj.location_id else ""

    def get_contact_phone(self, obj) -> str:
        """Numéro complet réservé aux membres connectés dont le téléphone est vérifié."""
        return obj.contact_phone if self._can_see_phone(obj) else ""

    def get_phone_hint(self, obj) -> str:
        return mask(obj.contact_phone)

    def get_phone_visible(self, obj) -> bool:
        return self._can_see_phone(obj)

    def get_is_mine(self, obj) -> bool:
        return self._mine(obj)
