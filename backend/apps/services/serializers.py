"""
Sérialisation des demandes.

Deux visages selon le lecteur :
- propriétaire (et administrateur) : tout, y compris l'adresse précise ;
- professionnel : jamais l'adresse précise (sauf prestataire retenu), jamais le téléphone ni l'e-mail
  du client, seulement son prénom et l'initiale de son nom.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.locations.models import Location
from apps.professions.models import Profession, ProfessionCategory, ProfessionSpecialty
from apps.profiles.reputation import reputation

from .models import ServiceRequest, ServiceRequestAttachment, ServiceRequestEvent
from .services import is_provider

Status = ServiceRequest.Status


def client_display_name(client) -> str:
    first = client.first_name or client.display_name or "Client"
    last = f" {client.last_name[0]}." if client.last_name else ""
    return f"{first}{last}"


class RequestAttachmentSerializer(serializers.ModelSerializer):
    download_path = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequestAttachment
        fields = ["id", "kind", "original_name", "content_type", "size_bytes", "download_path"]

    def get_download_path(self, obj) -> str:
        return f"/service-requests/{obj.request_id}/attachments/{obj.pk}/download/"


class EventSerializer(serializers.ModelSerializer):
    event_label = serializers.CharField(source="get_event_display", read_only=True)
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequestEvent
        fields = ["id", "event", "event_label", "from_status", "to_status", "note", "actor_name", "created_at"]

    def get_actor_name(self, obj) -> str:
        return client_display_name(obj.actor) if obj.actor else "Système"


class ServiceRequestWriteSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(queryset=ProfessionCategory.objects.filter(is_active=True))
    profession = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), required=False, allow_null=True
    )
    specialty = serializers.PrimaryKeyRelatedField(
        queryset=ProfessionSpecialty.objects.filter(is_active=True), required=False, allow_null=True
    )
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )

    class Meta:
        model = ServiceRequest
        fields = [
            "title",
            "description",
            "category",
            "profession",
            "specialty",
            "location",
            "location_text",
            "address_details",
            "budget_min",
            "budget_max",
            "desired_date",
            "urgency",
        ]

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 5:
            raise serializers.ValidationError("Le titre doit comporter au moins 5 caractères.")
        return value

    def validate_description(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Décrivez votre besoin (10 caractères minimum).")
        return value

    def validate_desired_date(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("La date souhaitée ne peut pas être dans le passé.")
        return value

    def validate(self, attrs):
        current = self.instance

        def value(name):
            return attrs[name] if name in attrs else getattr(current, name, None)

        category, profession, specialty = value("category"), value("profession"), value("specialty")
        if profession and profession.category_id != category.pk:
            raise serializers.ValidationError({"profession": ["Ce métier n'appartient pas à la catégorie choisie."]})
        if specialty and (not profession or specialty.profession_id != profession.pk):
            raise serializers.ValidationError({"specialty": ["Cette spécialité n'appartient pas au métier choisi."]})
        minimum, maximum = value("budget_min"), value("budget_max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise serializers.ValidationError({"budget_max": ["Le budget maximum doit être supérieur au minimum."]})
        return attrs


class _Base(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    profession = serializers.SerializerMethodField()
    specialty = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    urgency_label = serializers.CharField(source="get_urgency_display", read_only=True)
    attachments = RequestAttachmentSerializer(many=True, read_only=True)
    proposals_count = serializers.SerializerMethodField()
    conversations_count = serializers.SerializerMethodField()

    def get_category(self, obj) -> dict:
        return {"id": obj.category_id, "name": obj.category.name}

    def get_profession(self, obj) -> dict | None:
        return {"id": obj.profession_id, "name": obj.profession.name} if obj.profession else None

    def get_specialty(self, obj) -> dict | None:
        return {"id": obj.specialty_id, "name": obj.specialty.name} if obj.specialty else None

    def get_location_label(self, obj) -> str:
        parts = [obj.location.path_label if obj.location else "", obj.location_text]
        return ", ".join(part for part in parts if part)

    def get_proposals_count(self, obj) -> int:
        return getattr(obj, "proposals_count", None) or obj.proposals.filter(status__in=["PENDING", "ACCEPTED"]).count()

    def get_conversations_count(self, obj) -> int:
        return getattr(obj, "conversations_count", None) or obj.conversations.count()


def provider_summary(profile) -> dict:
    return {
        "id": str(profile.pk),
        "slug": profile.slug,
        "name": profile.public_name,
        "title": profile.professional_title,
        "photo": profile.profile_photo_thumbnail.url if profile.profile_photo_thumbnail else None,
        "reputation": reputation(profile),
    }


class OwnerServiceRequestSerializer(_Base):
    provider = serializers.SerializerMethodField()
    can_review = serializers.SerializerMethodField()
    review_id = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequest
        fields = [
            "id",
            "title",
            "description",
            "category",
            "profession",
            "specialty",
            "location",
            "location_label",
            "location_text",
            "address_details",
            "budget_min",
            "budget_max",
            "desired_date",
            "urgency",
            "urgency_label",
            "status",
            "status_label",
            "published_at",
            "expires_at",
            "selected_at",
            "started_at",
            "completed_at",
            "cancelled_at",
            "cancel_reason",
            "agreed_amount",
            "provider",
            "attachments",
            "proposals_count",
            "conversations_count",
            "can_review",
            "review_id",
            "allowed_actions",
            "created_at",
            "updated_at",
        ]

    def get_provider(self, obj) -> dict | None:
        return provider_summary(obj.provider) if obj.provider_id else None

    def get_review_id(self, obj) -> str | None:
        review = getattr(obj, "review", None)
        return str(review.pk) if review else None

    def get_can_review(self, obj) -> bool:
        window = timezone.now() - timedelta(days=settings.REVIEW_WINDOW_DAYS)
        return (
            obj.status == Status.COMPLETED
            and obj.provider_id is not None
            and getattr(obj, "review", None) is None
            and obj.completed_at is not None
            and obj.completed_at >= window
            and self.context["request"].user.pk == obj.client_id
        )

    def get_allowed_actions(self, obj) -> list[str]:
        actions = {
            Status.DRAFT: ["edit", "publish", "cancel", "delete"],
            Status.PUBLISHED: ["edit", "cancel"],
            Status.PROVIDER_SELECTED: ["complete", "cancel"],
            Status.IN_PROGRESS: ["complete", "cancel"],
        }.get(obj.status, [])
        return actions if self.context["request"].user.pk == obj.client_id else []


class ProfessionalServiceRequestSerializer(_Base):
    client_name = serializers.SerializerMethodField()
    address_details = serializers.SerializerMethodField()
    is_selected_provider = serializers.SerializerMethodField()
    agreed_amount = serializers.SerializerMethodField()
    my_proposal = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequest
        fields = [
            "id",
            "title",
            "description",
            "category",
            "profession",
            "specialty",
            "location_label",
            "budget_min",
            "budget_max",
            "desired_date",
            "urgency",
            "urgency_label",
            "status",
            "status_label",
            "published_at",
            "expires_at",
            "client_name",
            "address_details",
            "is_selected_provider",
            "agreed_amount",
            "my_proposal",
            "attachments",
            "proposals_count",
            "allowed_actions",
            "created_at",
        ]

    def _user(self):
        return self.context["request"].user

    def get_client_name(self, obj) -> str:
        return client_display_name(obj.client)

    def get_is_selected_provider(self, obj) -> bool:
        return is_provider(self._user(), obj)

    def get_address_details(self, obj) -> str:
        # Adresse précise : uniquement pour le prestataire retenu.
        return obj.address_details if is_provider(self._user(), obj) else ""

    def get_agreed_amount(self, obj) -> int | None:
        return obj.agreed_amount if is_provider(self._user(), obj) else None

    def get_my_proposal(self, obj) -> dict | None:
        proposal = obj.proposals.filter(professional__user=self._user()).order_by("-created_at").first()
        if proposal is None:
            return None
        return {"id": str(proposal.pk), "status": proposal.status, "amount": proposal.amount}

    def get_allowed_actions(self, obj) -> list[str]:
        user = self._user()
        actions = []
        if obj.status == Status.PUBLISHED and obj.client_id != user.pk:
            actions.append("send_proposal")
        if is_provider(user, obj) and obj.status == Status.PROVIDER_SELECTED:
            actions.append("start")
        return actions


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
