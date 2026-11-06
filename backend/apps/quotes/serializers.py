from django.utils import timezone
from rest_framework import serializers

from apps.portfolios.models import PortfolioItem
from apps.profiles.reputation import reputation
from apps.profiles.serializers import public_location_label
from apps.services.models import ServiceRequest

from .models import Proposal


def professional_summary(profile) -> dict:
    """Informations publiques utiles à la comparaison des propositions."""
    return {
        "id": str(profile.pk),
        "slug": profile.slug,
        "name": profile.public_name,
        "title": profile.professional_title,
        "profession": profile.main_profession.name if profile.main_profession_id else "",
        "photo": profile.profile_photo_thumbnail.url if profile.profile_photo_thumbnail else None,
        "location": public_location_label(profile),
        "phone_verified": profile.user.phone_verified,
        "portfolio_count": profile.portfolio_items.filter(visibility_status=PortfolioItem.Visibility.PUBLIC).count(),
        "years_of_experience": profile.years_of_experience,
        "reputation": reputation(profile),
    }


class ProposalSerializer(serializers.ModelSerializer):
    request = serializers.SerializerMethodField()
    professional = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    has_attachment = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()
    conversation_id = serializers.SerializerMethodField()

    class Meta:
        model = Proposal
        fields = [
            "id",
            "request",
            "professional",
            "description",
            "amount",
            "delay_days",
            "available_from",
            "conditions",
            "valid_until",
            "status",
            "status_label",
            "has_attachment",
            "attachment_name",
            "decision_note",
            "decided_at",
            "allowed_actions",
            "conversation_id",
            "created_at",
            "updated_at",
        ]

    def get_request(self, obj) -> dict:
        request = obj.request
        return {
            "id": str(request.pk),
            "title": request.title,
            "status": request.status,
            "client_id": str(request.client_id),
        }

    def get_professional(self, obj) -> dict:
        return professional_summary(obj.professional)

    def get_has_attachment(self, obj) -> bool:
        return bool(obj.attachment)

    def get_allowed_actions(self, obj) -> list[str]:
        user = self.context["request"].user
        actions: list[str] = []
        if obj.status == Proposal.Status.PENDING and obj.request.status == ServiceRequest.Status.PUBLISHED:
            if obj.request.client_id == user.pk:
                actions += ["accept", "reject"]
            if obj.professional.user_id == user.pk:
                actions += ["edit", "withdraw"]
        return actions

    def get_conversation_id(self, obj) -> str | None:
        conversation = obj.request.conversations.filter(participants__user_id=obj.professional.user_id).first()
        return str(conversation.pk) if conversation else None


class ProposalWriteSerializer(serializers.ModelSerializer):
    request = serializers.UUIDField(write_only=True, required=False)

    class Meta:
        model = Proposal
        fields = ["request", "description", "amount", "delay_days", "available_from", "conditions", "valid_until"]

    def validate_description(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Décrivez la solution proposée (10 caractères minimum).")
        return value

    def validate_amount(self, value):
        if value < 1:
            raise serializers.ValidationError("Le montant doit être supérieur à 0.")
        return value

    def validate_available_from(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("La date de disponibilité ne peut pas être dans le passé.")
        return value

    def validate_valid_until(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("La date de validité ne peut pas être dans le passé.")
        return value

    def validate(self, attrs):
        if self.instance is None and "request" not in attrs:
            raise serializers.ValidationError({"request": ["La demande concernée est obligatoire."]})
        if self.instance is not None:
            attrs.pop("request", None)  # une proposition ne change jamais de demande
        return attrs


class DecisionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
