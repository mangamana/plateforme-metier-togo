"""
Sérialisation des profils.

Deux familles distinctes :
- serializers « propriétaire » : tout le contenu du profil pour son titulaire ;
- serializers « publics » : uniquement ce qui peut être montré à tous. Ils n'exposent
  JAMAIS l'adresse précise, les coordonnées GPS, les documents justificatifs, les
  coordonnées privées du compte ni les réalisations privées.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.validators import normalize_phone_number, validate_e164
from apps.administration.verification import validated_badges
from apps.locations.models import Location, LocationType
from apps.professions.models import Profession, ProfessionSpecialty, Skill
from apps.professions.serializers import ProfessionSerializer

from .completion import compute_completion
from .models import (
    Language,
    ProfessionalExperience,
    ProfessionalProfile,
    ProfessionalQualification,
    ProfessionalSkill,
    ProfileLanguage,
    ServiceArea,
    TrainerProfile,
)
from .reputation import reputation
from .services import publication_requirements


def absolute_url(request, field_file) -> str | None:
    if not field_file:
        return None
    url = field_file.url
    return request.build_absolute_uri(url) if request is not None else url


def location_summary(location: Location | None) -> dict | None:
    if location is None:
        return None
    return {"id": location.pk, "name": location.name, "location_type": location.location_type}


# --------------------------------------------------------------------------
# Éléments du profil
# --------------------------------------------------------------------------
class ProfessionalSkillSerializer(serializers.ModelSerializer):
    skill = serializers.SerializerMethodField()
    skill_id = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.filter(is_active=True), source="skill", write_only=True, required=False
    )
    skill_name = serializers.CharField(write_only=True, required=False, max_length=100)
    level_label = serializers.CharField(source="get_level_display", read_only=True)

    class Meta:
        model = ProfessionalSkill
        fields = [
            "id",
            "skill",
            "skill_id",
            "skill_name",
            "level",
            "level_label",
            "years_of_practice",
            "description",
            "is_primary",
        ]

    def get_skill(self, obj) -> dict:
        return {"id": obj.skill_id, "name": obj.skill.name, "status": obj.skill.status}

    def validate(self, attrs):
        if self.instance is None and not attrs.get("skill") and not attrs.get("skill_name"):
            raise serializers.ValidationError({"skill_id": ["Choisissez une compétence ou saisissez son nom."]})
        return attrs


class LocationRelatedField(serializers.PrimaryKeyRelatedField):
    def __init__(self, allowed_types=None, **kwargs):
        self.allowed_types = allowed_types
        kwargs.setdefault("queryset", Location.objects.filter(is_active=True))
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_null", True)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        location = super().to_internal_value(data)
        if self.allowed_types and location.location_type not in self.allowed_types:
            labels = ", ".join(LocationType(t).label.lower() for t in self.allowed_types)
            raise serializers.ValidationError(f"Cette localité doit être de type : {labels}.")
        return location


class ExperienceSerializer(serializers.ModelSerializer):
    location = LocationRelatedField()
    location_label = serializers.SerializerMethodField()

    class Meta:
        model = ProfessionalExperience
        fields = [
            "id",
            "position",
            "organization",
            "description",
            "start_date",
            "end_date",
            "is_current",
            "location",
            "location_text",
            "location_label",
        ]

    def get_location_label(self, obj) -> str:
        return obj.location.path_label if obj.location else obj.location_text

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        is_current = attrs.get("is_current", getattr(self.instance, "is_current", False))
        today = timezone.localdate()
        if start and start > today:
            raise serializers.ValidationError({"start_date": ["La date de début ne peut pas être dans le futur."]})
        if is_current:
            attrs["end_date"] = None
        elif end and start and end < start:
            raise serializers.ValidationError({"end_date": ["La date de fin doit suivre la date de début."]})
        return attrs


class QualificationSerializer(serializers.ModelSerializer):
    verification_status_label = serializers.CharField(source="get_verification_status_display", read_only=True)
    has_document = serializers.SerializerMethodField()

    class Meta:
        model = ProfessionalQualification
        fields = [
            "id",
            "title",
            "issuing_organization",
            "description",
            "issue_date",
            "expiry_date",
            "verification_status",
            "verification_status_label",
            "has_document",
            "document_name",
        ]
        # Le statut de vérification n'est JAMAIS modifiable par le titulaire.
        read_only_fields = ["verification_status", "document_name"]

    def get_has_document(self, obj) -> bool:
        return bool(obj.document)

    def validate(self, attrs):
        issue = attrs.get("issue_date", getattr(self.instance, "issue_date", None))
        expiry = attrs.get("expiry_date", getattr(self.instance, "expiry_date", None))
        if issue and expiry and expiry < issue:
            raise serializers.ValidationError(
                {"expiry_date": ["La date d'expiration doit suivre la date d'obtention."]}
            )
        return attrs


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["id", "name", "code"]


class ProfileLanguageSerializer(serializers.ModelSerializer):
    language = LanguageSerializer(read_only=True)
    language_id = serializers.PrimaryKeyRelatedField(
        queryset=Language.objects.filter(is_active=True), source="language", write_only=True
    )
    level_label = serializers.CharField(source="get_level_display", read_only=True)

    class Meta:
        model = ProfileLanguage
        fields = ["id", "language", "language_id", "level", "level_label"]


class ServiceAreaSerializer(serializers.ModelSerializer):
    location = LocationRelatedField(required=True, allow_null=False)
    location_label = serializers.CharField(source="location.path_label", read_only=True)
    location_type = serializers.CharField(source="location.location_type", read_only=True)

    class Meta:
        model = ServiceArea
        fields = ["id", "location", "location_label", "location_type", "radius_km", "notes"]


# --------------------------------------------------------------------------
# Profil : vue du propriétaire
# --------------------------------------------------------------------------
class ProfessionalProfileSerializer(serializers.ModelSerializer):
    public_name = serializers.CharField(read_only=True)
    profile_photo_url = serializers.SerializerMethodField()
    profile_photo_thumbnail_url = serializers.SerializerMethodField()
    cover_photo_url = serializers.SerializerMethodField()
    main_profession = serializers.SerializerMethodField()
    other_professions = serializers.SerializerMethodField()
    specialties = serializers.SerializerMethodField()
    region = serializers.SerializerMethodField()
    prefecture = serializers.SerializerMethodField()
    commune = serializers.SerializerMethodField()
    quarter = serializers.SerializerMethodField()
    completion = serializers.SerializerMethodField()
    publication = serializers.SerializerMethodField()
    counts = serializers.SerializerMethodField()
    reputation = serializers.SerializerMethodField()
    public_location = serializers.SerializerMethodField()

    class Meta:
        model = ProfessionalProfile
        fields = [
            "id",
            "slug",
            "public_name",
            "professional_title",
            "short_description",
            "biography",
            "years_of_experience",
            "profile_photo_url",
            "profile_photo_thumbnail_url",
            "cover_photo_url",
            "main_profession",
            "other_professions",
            "specialties",
            "phone_number_public",
            "whatsapp_number",
            "email_public",
            "website",
            "region",
            "prefecture",
            "commune",
            "quarter",
            "locality_details",
            "address_details",
            "latitude",
            "longitude",
            "public_location_precision",
            "public_location",
            "can_travel",
            "accepts_remote_work",
            "availability_status",
            "available_from",
            "is_available",
            "availability_message",
            "availability_updated_at",
            "pricing_mode",
            "indicative_min_price",
            "indicative_max_price",
            "currency",
            "profile_completion_percentage",
            "completion",
            "visibility_status",
            "publication",
            "counts",
            "reputation",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _request(self):
        return self.context.get("request")

    def get_profile_photo_url(self, obj) -> str | None:
        return absolute_url(self._request(), obj.profile_photo)

    def get_profile_photo_thumbnail_url(self, obj) -> str | None:
        return absolute_url(self._request(), obj.profile_photo_thumbnail)

    def get_cover_photo_url(self, obj) -> str | None:
        return absolute_url(self._request(), obj.cover_photo)

    def get_main_profession(self, obj) -> dict | None:
        return ProfessionSerializer(obj.main_profession).data if obj.main_profession else None

    def get_other_professions(self, obj) -> list[dict]:
        return [{"id": p.pk, "name": p.name} for p in obj.other_professions.all()]

    def get_specialties(self, obj) -> list[dict]:
        return [{"id": s.pk, "name": s.name, "profession_id": s.profession_id} for s in obj.specialties.all()]

    def get_region(self, obj) -> dict | None:
        return location_summary(obj.region)

    def get_prefecture(self, obj) -> dict | None:
        return location_summary(obj.prefecture)

    def get_commune(self, obj) -> dict | None:
        return location_summary(obj.commune)

    def get_quarter(self, obj) -> dict | None:
        return location_summary(obj.quarter)

    def get_public_location(self, obj) -> str:
        return public_location_label(obj)

    def get_completion(self, obj) -> dict:
        percentage, criteria = compute_completion(obj)
        return {"percentage": percentage, "criteria": criteria}

    def get_publication(self, obj) -> dict:
        return {
            "status": obj.visibility_status,
            "status_label": obj.get_visibility_status_display(),
            "published_at": obj.published_at,
            "suspension_reason": obj.suspension_reason,
            "requirements": publication_requirements(obj),
        }

    def get_reputation(self, obj) -> dict:
        return reputation(obj)

    def get_counts(self, obj) -> dict:
        from apps.portfolios.models import PortfolioItem

        return {
            "skills": obj.skills.count(),
            "experiences": obj.experiences.count(),
            "qualifications": obj.qualifications.count(),
            "languages": obj.languages.count(),
            "service_areas": obj.service_areas.count(),
            "portfolio_total": obj.portfolio_items.count(),
            "portfolio_public": obj.portfolio_items.filter(visibility_status=PortfolioItem.Visibility.PUBLIC).count(),
        }


class ProfessionalProfileUpdateSerializer(serializers.ModelSerializer):
    """Champs modifiables par le titulaire. Statut, complétion et slug ne le sont jamais."""

    main_profession = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), required=False, allow_null=True
    )
    other_professions = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), many=True, required=False
    )
    specialties = serializers.PrimaryKeyRelatedField(
        queryset=ProfessionSpecialty.objects.filter(is_active=True), many=True, required=False
    )
    region = LocationRelatedField(allowed_types={LocationType.REGION})
    prefecture = LocationRelatedField(allowed_types={LocationType.PREFECTURE})
    commune = LocationRelatedField(allowed_types={LocationType.COMMUNE})
    quarter = LocationRelatedField(
        allowed_types={LocationType.QUARTER, LocationType.VILLAGE, LocationType.CANTON, LocationType.DISTRICT}
    )
    phone_number_public = serializers.CharField(required=False, allow_blank=True, max_length=20)
    whatsapp_number = serializers.CharField(required=False, allow_blank=True, max_length=20)

    class Meta:
        model = ProfessionalProfile
        fields = [
            "professional_title",
            "short_description",
            "biography",
            "years_of_experience",
            "main_profession",
            "other_professions",
            "specialties",
            "phone_number_public",
            "whatsapp_number",
            "email_public",
            "website",
            "region",
            "prefecture",
            "commune",
            "quarter",
            "locality_details",
            "address_details",
            "latitude",
            "longitude",
            "public_location_precision",
            "can_travel",
            "accepts_remote_work",
            "pricing_mode",
            "indicative_min_price",
            "indicative_max_price",
        ]

    def validate_phone_number_public(self, value):
        if not value:
            return ""
        value = normalize_phone_number(value)
        try:
            validate_e164(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value

    def validate_whatsapp_number(self, value):
        return self.validate_phone_number_public(value)

    def validate(self, attrs):
        current = self.instance

        def value(name):
            return attrs[name] if name in attrs else getattr(current, name)

        # Hiérarchie géographique cohérente.
        chain = [("prefecture", "region"), ("commune", "prefecture"), ("quarter", "commune")]
        for child_name, parent_name in chain:
            child, parent = value(child_name), value(parent_name)
            if child and not parent:
                raise serializers.ValidationError({parent_name: ["Renseignez d'abord ce niveau."]})
            if child and parent and not child.is_within(parent):
                raise serializers.ValidationError(
                    {child_name: ["Cette localité n'appartient pas au niveau supérieur choisi."]}
                )

        latitude, longitude = value("latitude"), value("longitude")
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({"latitude": ["Renseignez la latitude et la longitude ensemble."]})

        minimum, maximum = value("indicative_min_price"), value("indicative_max_price")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise serializers.ValidationError(
                {"indicative_max_price": ["Le prix maximum doit être supérieur au minimum."]}
            )

        # Les spécialités doivent appartenir aux métiers déclarés.
        if "specialties" in attrs:
            professions = {p.pk for p in ([value("main_profession")] if value("main_profession") else [])}
            others = attrs.get("other_professions")
            professions |= {p.pk for p in (others if others is not None else current.other_professions.all())}
            invalid = [s.name for s in attrs["specialties"] if s.profession_id not in professions]
            if invalid:
                raise serializers.ValidationError(
                    {"specialties": [f"Spécialité(s) hors de vos métiers : {', '.join(invalid)}."]}
                )
        return attrs


class AvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfessionalProfile
        fields = ["availability_status", "availability_message", "available_from"]
        extra_kwargs = {"availability_status": {"required": True}}

    def validate(self, attrs):
        status = attrs.get("availability_status")
        available_from = attrs.get("available_from")
        if status == ProfessionalProfile.Availability.FROM_DATE:
            if available_from is None:
                raise serializers.ValidationError(
                    {"available_from": ["Indiquez la date à partir de laquelle vous êtes disponible."]}
                )
            if available_from < timezone.localdate():
                raise serializers.ValidationError({"available_from": ["Cette date ne peut pas être dans le passé."]})
        return attrs


# --------------------------------------------------------------------------
# Profil public
# --------------------------------------------------------------------------
PRECISION_ORDER = ["REGION", "PREFECTURE", "COMMUNE", "QUARTER"]


def public_location_label(profile: ProfessionalProfile) -> str:
    """Localisation affichée publiquement, jamais plus précise que le niveau choisi."""
    allowed = PRECISION_ORDER.index(profile.public_location_precision)
    levels = [profile.region, profile.prefecture, profile.commune]
    quarter = profile.quarter.name if profile.quarter else profile.locality_details.strip()
    parts = [loc.name for index, loc in enumerate(levels) if loc and index <= allowed]
    if allowed >= 3 and quarter:
        parts.append(quarter)
    return ", ".join(reversed(parts))


class PublicProfileSerializer(serializers.ModelSerializer):
    public_name = serializers.CharField(read_only=True)
    profile_photo_url = serializers.SerializerMethodField()
    cover_photo_url = serializers.SerializerMethodField()
    main_profession = serializers.SerializerMethodField()
    other_professions = serializers.SerializerMethodField()
    specialties = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()
    experiences = serializers.SerializerMethodField()
    qualifications = serializers.SerializerMethodField()
    languages = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    service_areas = serializers.SerializerMethodField()
    availability = serializers.SerializerMethodField()
    pricing = serializers.SerializerMethodField()
    contacts = serializers.SerializerMethodField()
    verifications = serializers.SerializerMethodField()
    portfolio = serializers.SerializerMethodField()
    reputation = serializers.SerializerMethodField()
    acquired_skills = serializers.SerializerMethodField()

    class Meta:
        model = ProfessionalProfile
        fields = [
            "slug",
            "public_name",
            "professional_title",
            "short_description",
            "biography",
            "years_of_experience",
            "profile_photo_url",
            "cover_photo_url",
            "main_profession",
            "other_professions",
            "specialties",
            "skills",
            "experiences",
            "qualifications",
            "languages",
            "location",
            "service_areas",
            "availability",
            "pricing",
            "contacts",
            "verifications",
            "portfolio",
            "reputation",
            "acquired_skills",
            "updated_at",
        ]

    def _request(self):
        return self.context.get("request")

    def get_profile_photo_url(self, obj) -> str | None:
        return absolute_url(self._request(), obj.profile_photo)

    def get_cover_photo_url(self, obj) -> str | None:
        return absolute_url(self._request(), obj.cover_photo)

    def get_main_profession(self, obj) -> dict | None:
        return ProfessionSerializer(obj.main_profession).data if obj.main_profession else None

    def get_other_professions(self, obj) -> list:
        return [p.name for p in obj.other_professions.all()]

    def get_specialties(self, obj) -> list:
        return [s.name for s in obj.specialties.all()]

    def get_skills(self, obj) -> list:
        return [
            {
                "name": item.skill.name,
                "level": item.level,
                "level_label": item.get_level_display(),
                "years_of_practice": item.years_of_practice,
                "description": item.description,
                "is_primary": item.is_primary,
            }
            for item in obj.skills.select_related("skill")
        ]

    def get_experiences(self, obj) -> list:
        return [
            {
                "position": e.position,
                "organization": e.organization,
                "description": e.description,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "is_current": e.is_current,
                "location": e.location.path_label if e.location else e.location_text,
            }
            for e in obj.experiences.select_related("location")
        ]

    def get_qualifications(self, obj) -> list:
        # Statut réel uniquement ; le document lui-même n'est jamais exposé.
        return [
            {
                "title": q.title,
                "issuing_organization": q.issuing_organization,
                "issue_date": q.issue_date,
                "expiry_date": q.expiry_date,
                "verification_status": q.verification_status,
                "verification_status_label": q.get_verification_status_display(),
            }
            for q in obj.qualifications.all()
        ]

    def get_languages(self, obj) -> list:
        return [
            {"name": item.language.name, "level_label": item.get_level_display()}
            for item in obj.languages.select_related("language")
        ]

    def get_location(self, obj) -> dict:
        return {"label": public_location_label(obj), "precision": obj.public_location_precision}

    def get_service_areas(self, obj) -> list:
        return [
            {"label": area.location.path_label, "radius_km": area.radius_km, "notes": area.notes}
            for area in obj.service_areas.select_related("location")
        ]

    def get_availability(self, obj) -> dict:
        return {
            "status": obj.availability_status,
            "label": obj.get_availability_status_display(),
            "message": obj.availability_message,
            "available_from": obj.available_from,
            "can_travel": obj.can_travel,
            "accepts_remote_work": obj.accepts_remote_work,
        }

    def get_pricing(self, obj) -> dict:
        return {
            "mode": obj.pricing_mode,
            "mode_label": obj.get_pricing_mode_display(),
            "min": obj.indicative_min_price,
            "max": obj.indicative_max_price,
            "currency": obj.currency,
            "is_indicative": True,
        }

    def get_contacts(self, obj) -> dict:
        # Uniquement les coordonnées que le professionnel a choisi d'afficher.
        return {"phone": obj.phone_number_public, "email": obj.email_public, "website": obj.website}

    def get_verifications(self, obj) -> dict:
        # Seules les vérifications réellement effectuées : téléphone (code SMS) et qualifications vérifiées.
        return {
            "phone_verified": obj.user.phone_verified,
            "verified_qualifications": obj.qualifications.filter(
                verification_status=ProfessionalQualification.VerificationStatus.VERIFIED
            ).count(),
            # Vérifications validées par l'administration (libellés seulement : jamais de document).
            "badges": validated_badges(obj.user),
        }

    def get_reputation(self, obj) -> dict:
        return reputation(obj)

    def get_acquired_skills(self, obj) -> list[dict]:
        """Compétences validées en formation, visibles seulement si l'apprenant les a rendues publiques."""
        from apps.training.models import AcquiredSkill

        rows = AcquiredSkill.objects.filter(learner_id=obj.user_id, is_public=True).select_related(
            "skill", "training", "training__organization", "training__trainer"
        )
        return [
            {
                "skill": r.skill.name,
                "training": r.training.title,
                "provider": r.training.provider_name,
                "acquired_at": r.acquired_at,
            }
            for r in rows
        ]

    def get_portfolio(self, obj) -> list:
        # Import local : l'application portfolios dépend elle-même des profils.
        from apps.portfolios.models import PortfolioItem
        from apps.portfolios.serializers import PortfolioItemSerializer

        items = obj.portfolio_items.filter(
            visibility_status=PortfolioItem.Visibility.PUBLIC, suspended_by_admin=False
        ).prefetch_related("media")
        return PortfolioItemSerializer(items, many=True, context=self.context).data


# --------------------------------------------------------------------------
# Profil formateur
# --------------------------------------------------------------------------
class TrainerProfileSerializer(serializers.ModelSerializer):
    domains_of_training = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), many=True, required=False
    )
    languages = serializers.PrimaryKeyRelatedField(
        queryset=Language.objects.filter(is_active=True), many=True, required=False
    )
    training_formats = serializers.ListField(
        child=serializers.ChoiceField(choices=TrainerProfile.Format.choices), required=False
    )
    has_professional_profile = serializers.SerializerMethodField()
    domains_detail = serializers.SerializerMethodField()

    class Meta:
        model = TrainerProfile
        fields = [
            "id",
            "presentation",
            "domains_of_training",
            "teaching_experience",
            "teaching_years",
            "training_formats",
            "availability",
            "languages",
            "indicative_price",
            "currency",
            "has_professional_profile",
            "domains_detail",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "currency", "has_professional_profile", "domains_detail", "created_at", "updated_at"]

    def get_domains_detail(self, obj) -> list:
        return [{"id": p.pk, "name": p.name} for p in obj.domains_of_training.all()]

    def get_has_professional_profile(self, obj) -> bool:
        return obj.professional_profile_id is not None

    def validate_training_formats(self, value):
        return list(dict.fromkeys(value))  # sans doublons
