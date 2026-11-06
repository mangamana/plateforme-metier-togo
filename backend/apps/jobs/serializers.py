"""
Sérialisation du module Emploi et missions.

Confidentialité : le catalogue n'expose jamais le téléphone d'un recruteur ni l'adresse précise d'une mission
(réservée aux candidats acceptés) ; le recruteur ne voit le téléphone d'un candidat qu'une fois accepté.
"""

from django.utils import timezone
from rest_framework import serializers

from apps.locations.models import Location
from apps.organizations.models import OrganizationProfile
from apps.professions.models import Profession, ProfessionCategory, Skill
from apps.profiles.reputation import reputation
from apps.profiles.serializers import public_location_label
from apps.profiles.services import is_publicly_visible

from . import services
from .models import Interview, JobApplication, Opportunity

Status = Opportunity.Status
AppStatus = JobApplication.Status

TRAINEE_NOTICE = (
    "Un stage ou un apprentissage s'inscrit dans un cadre de formation et obéit à des règles propres "
    "(convention, durée, gratification éventuelle) : ce n'est pas un emploi ordinaire. "
    "Vérifiez les conditions avant de candidater."
)


def request_of(serializer):
    return serializer.context.get("request")


def user_of(serializer):
    request = request_of(serializer)
    return request.user if request is not None and request.user.is_authenticated else None


def compensation_label(o: Opportunity) -> str:
    if (
        o.compensation_period == Opportunity.Period.TO_DISCUSS
        and o.compensation_min is None
        and o.compensation_max is None
    ):
        return "À discuter"

    def fmt(value):
        return f"{value:,}".replace(",", " ")

    if o.compensation_min is not None and o.compensation_max is not None and o.compensation_min != o.compensation_max:
        amount = f"{fmt(o.compensation_min)} – {fmt(o.compensation_max)} FCFA"
    elif o.compensation_min is not None or o.compensation_max is not None:
        amount = f"{fmt(o.compensation_min if o.compensation_min is not None else o.compensation_max)} FCFA"
    else:
        return "À discuter"
    suffix = "" if o.compensation_period == Opportunity.Period.TO_DISCUSS else f" {o.get_compensation_period_display()}"
    return amount + suffix


# --------------------------------------------------------------------------
# Offres et missions
# --------------------------------------------------------------------------
class OpportunityCardSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    profession = serializers.SerializerMethodField()
    poster = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    compensation = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()
    notice = serializers.SerializerMethodField()
    type_label = serializers.CharField(source="get_opportunity_type_display", read_only=True)
    work_mode_label = serializers.CharField(source="get_work_mode_display", read_only=True)
    experience_label = serializers.CharField(source="get_experience_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Opportunity
        fields = [
            "id",
            "slug",
            "kind",
            "opportunity_type",
            "type_label",
            "title",
            "category",
            "profession",
            "poster",
            "work_mode",
            "work_mode_label",
            "experience",
            "experience_label",
            "positions",
            "compensation",
            "is_urgent",
            "start_date",
            "end_date",
            "application_deadline",
            "location_label",
            "status",
            "status_label",
            "published_at",
            "skills",
            "notice",
        ]

    def get_category(self, obj) -> dict:
        return {"id": obj.category_id, "name": obj.category.name}

    def get_profession(self, obj) -> dict | None:
        return {"id": obj.profession_id, "name": obj.profession.name} if obj.profession_id else None

    def get_poster(self, obj) -> dict:
        if obj.organization_id:
            org = obj.organization
            return {
                "kind": "organization",
                "name": org.organization_name,
                "slug": org.slug,
                "verified": org.verification_status == OrganizationProfile.VerificationStatus.VERIFIED,
            }
        return {"kind": "person", "name": services.poster_name(obj), "slug": None, "verified": False}

    def get_location_label(self, obj) -> str:
        parts = [obj.location.path_label if obj.location_id else "", obj.locality_details]
        return ", ".join(p for p in parts if p)

    def get_compensation(self, obj) -> dict:
        return {
            "min": obj.compensation_min,
            "max": obj.compensation_max,
            "period": obj.compensation_period,
            "label": compensation_label(obj),
        }

    def get_skills(self, obj) -> list[str]:
        return [skill.name for skill in obj.skills.all()][:8]

    def get_notice(self, obj) -> str:
        return TRAINEE_NOTICE if obj.opportunity_type in Opportunity.TRAINEE_TYPES else ""


class OpportunityDetailSerializer(OpportunityCardSerializer):
    my_application = serializers.SerializerMethodField()
    apply_blocked_reason = serializers.SerializerMethodField()
    skills_detail = serializers.SerializerMethodField()
    address_details = serializers.SerializerMethodField()
    poster_about = serializers.SerializerMethodField()

    class Meta(OpportunityCardSerializer.Meta):
        fields = OpportunityCardSerializer.Meta.fields + [
            "description",
            "qualifications",
            "conditions",
            "selection_process",
            "work_period",
            "estimated_duration",
            "start_time",
            "end_time",
            "my_application",
            "apply_blocked_reason",
            "skills_detail",
            "address_details",
            "poster_about",
        ]

    def get_skills_detail(self, obj) -> list[dict]:
        return [{"id": skill.pk, "name": skill.name} for skill in obj.skills.all()]

    def get_my_application(self, obj) -> dict | None:
        user = user_of(self)
        application = obj.applications.filter(applicant=user).first() if user else None
        return {"id": str(application.pk), "status": application.status} if application else None

    def get_apply_blocked_reason(self, obj) -> str | None:
        if obj.status == Status.FILLED:
            return "Cette offre est pourvue."
        if obj.status != Status.PUBLISHED:
            return "Cette offre n'accepte plus de candidatures."
        if obj.application_deadline and timezone.localdate() > obj.application_deadline:
            return "La date limite de candidature est dépassée."
        return None

    def get_address_details(self, obj) -> str:
        """Adresse précise : seulement pour un candidat accepté (et le recruteur)."""
        user = user_of(self)
        if user is None or not obj.address_details:
            return ""
        if (
            services.can_manage(user, obj)
            or obj.applications.filter(applicant=user, status=AppStatus.ACCEPTED).exists()
        ):
            return obj.address_details
        return ""

    def get_poster_about(self, obj) -> str:
        return obj.organization.description[:400] if obj.organization_id else ""


class ManagedOpportunitySerializer(OpportunityDetailSerializer):
    applications_total = serializers.IntegerField(read_only=True, default=0)
    pending_total = serializers.IntegerField(read_only=True, default=0)
    accepted_total = serializers.IntegerField(read_only=True, default=0)
    allowed_actions = serializers.SerializerMethodField()
    publication_errors = serializers.SerializerMethodField()
    skill_ids = serializers.SerializerMethodField()
    location = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta(OpportunityDetailSerializer.Meta):
        fields = OpportunityDetailSerializer.Meta.fields + [
            "applications_total",
            "pending_total",
            "accepted_total",
            "allowed_actions",
            "publication_errors",
            "skill_ids",
            "location",
            "locality_details",
            "status_note",
            "suspended_by_admin",
            "created_at",
            "updated_at",
        ]

    def get_skill_ids(self, obj) -> list[int]:
        return [skill.pk for skill in obj.skills.all()]

    def get_publication_errors(self, obj) -> dict:
        return services.publication_errors(obj) if obj.status == Status.DRAFT else {}

    def get_allowed_actions(self, obj) -> list[str]:
        S, actions = Status, []
        if obj.status in services.EDITABLE:
            actions.append("edit")
        if obj.status == S.DRAFT:
            actions += ["publish", "delete", "archive"]
        if obj.status in (S.PUBLISHED, S.PENDING_REVIEW):
            actions.append("suspend")
        if obj.status == S.SUSPENDED and not obj.suspended_by_admin:
            actions.append("resume")
        if obj.status in (S.PUBLISHED, S.SUSPENDED):
            actions.append("fill")
        if obj.status in (S.PENDING_REVIEW, S.PUBLISHED, S.SUSPENDED):
            actions.append("cancel")
        if obj.status in (S.FILLED, S.EXPIRED, S.CANCELLED):
            actions.append("archive")
        return actions


class OpportunityWriteSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(queryset=ProfessionCategory.objects.filter(is_active=True))
    profession = serializers.PrimaryKeyRelatedField(
        queryset=Profession.objects.filter(is_active=True), required=False, allow_null=True
    )
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True), required=False, allow_null=True
    )
    skills = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.filter(is_active=True, status="VALIDATED"), many=True, required=False
    )
    as_organization = serializers.BooleanField(required=False, write_only=True, default=False)

    class Meta:
        model = Opportunity
        fields = [
            "opportunity_type",
            "title",
            "description",
            "category",
            "profession",
            "skills",
            "positions",
            "experience",
            "qualifications",
            "compensation_min",
            "compensation_max",
            "compensation_period",
            "work_period",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
            "estimated_duration",
            "application_deadline",
            "work_mode",
            "location",
            "locality_details",
            "address_details",
            "conditions",
            "selection_process",
            "is_urgent",
            "as_organization",
        ]
        extra_kwargs = {"description": {"required": False, "allow_blank": True}}

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 5:
            raise serializers.ValidationError("Le titre doit comporter au moins 5 caractères.")
        return value

    def validate_positions(self, value):
        if value < 1:
            raise serializers.ValidationError("Au moins 1 poste ou personne.")
        return value

    def validate(self, attrs):
        current = self.instance

        def value(name):
            return attrs[name] if name in attrs else getattr(current, name, None)

        category, profession = value("category"), value("profession")
        if profession and category and profession.category_id != category.pk:
            raise serializers.ValidationError({"profession": ["Ce métier n'appartient pas à la catégorie choisie."]})
        minimum, maximum = value("compensation_min"), value("compensation_max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise serializers.ValidationError({"compensation_max": ["Le maximum doit être supérieur au minimum."]})
        start, end = value("start_date"), value("end_date")
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": ["La date de fin doit suivre la date de début."]})
        if start and end and start == end:
            start_time, end_time = value("start_time"), value("end_time")
            if start_time and end_time and end_time <= start_time:
                raise serializers.ValidationError({"end_time": ["L'heure de fin doit suivre l'heure de début."]})
        if self.instance is None and "description" not in attrs:
            attrs["description"] = ""
        return attrs


class JobCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


# --------------------------------------------------------------------------
# Candidatures et entretiens
# --------------------------------------------------------------------------
class InterviewSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    mode_label = serializers.CharField(source="get_mode_display", read_only=True)
    context = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = Interview
        fields = [
            "id",
            "application",
            "scheduled_at",
            "duration_minutes",
            "mode",
            "mode_label",
            "location_or_link",
            "message",
            "candidate_message",
            "status",
            "status_label",
            "context",
            "allowed_actions",
            "created_at",
        ]
        read_only_fields = ["id", "application", "candidate_message", "status", "created_at"]

    def get_context(self, obj) -> dict:
        application = obj.application
        return {
            "application": str(application.pk),
            "opportunity_id": str(application.opportunity_id),
            "opportunity_title": application.opportunity.title,
            "candidate": services.person_label(application.applicant),
        }

    def get_allowed_actions(self, obj) -> list[str]:
        user = user_of(self)
        if user is None:
            return []
        if obj.application.applicant_id == user.pk and obj.status == Interview.Status.PROPOSED:
            return ["accept", "decline", "change"]
        if services.can_manage(user, obj.application.opportunity) and obj.status in (
            Interview.Status.PROPOSED,
            Interview.Status.ACCEPTED,
            Interview.Status.CHANGE_REQUESTED,
        ):
            return ["cancel"]
        return []


class InterviewCreateSerializer(serializers.Serializer):
    application = serializers.UUIDField()
    scheduled_at = serializers.DateTimeField()
    duration_minutes = serializers.IntegerField(min_value=5, max_value=480, required=False, allow_null=True)
    mode = serializers.ChoiceField(choices=Interview.Mode.choices)
    location_or_link = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class InterviewResponseSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=[("accept", ""), ("decline", ""), ("change", "")])
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class JobApplicationSerializer(serializers.ModelSerializer):
    """Vue du candidat. La note interne du recruteur n'y figure jamais."""

    opportunity = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    has_cv = serializers.SerializerMethodField()
    interviews = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()
    conversation_id = serializers.SerializerMethodField()

    class Meta:
        model = JobApplication
        fields = [
            "id",
            "opportunity",
            "status",
            "status_label",
            "message",
            "has_cv",
            "cv_name",
            "decision_message",
            "decided_at",
            "interviews",
            "allowed_actions",
            "conversation_id",
            "created_at",
            "updated_at",
        ]

    def get_opportunity(self, obj) -> dict:
        o = obj.opportunity
        return {
            "id": str(o.pk),
            "title": o.title,
            "kind": o.kind,
            "type_label": o.get_opportunity_type_display(),
            "status": o.status,
            "status_label": o.get_status_display(),
            "poster_name": services.poster_name(o),
            "start_date": o.start_date,
            "application_deadline": o.application_deadline,
        }

    def get_has_cv(self, obj) -> bool:
        return bool(obj.cv_file)

    def get_interviews(self, obj) -> list[dict]:
        return InterviewSerializer(obj.interviews.all(), many=True, context=self.context).data

    def get_allowed_actions(self, obj) -> list[str]:
        user = user_of(self)
        if user is None:
            return []
        actions = []
        if obj.applicant_id == user.pk and obj.status in services.WITHDRAWABLE:
            actions.append("withdraw")
        if services.can_manage(user, obj.opportunity):
            if obj.opportunity.status in services.REVIEWABLE_OFFER:
                actions += sorted(services.TRANSITIONS.get(obj.status, set()))
            if obj.status in services.LIVE_APPLICATION:
                actions.append("interview")
        return actions

    def get_conversation_id(self, obj) -> str | None:
        user = user_of(self)
        if user is None:
            return None
        conversation = obj.conversations.filter(participants__user=user).first()
        return str(conversation.pk) if conversation else None


class RecruiterApplicationSerializer(JobApplicationSerializer):
    applicant = serializers.SerializerMethodField()
    recruiter_note = serializers.CharField(read_only=True)

    class Meta(JobApplicationSerializer.Meta):
        fields = JobApplicationSerializer.Meta.fields + ["applicant", "recruiter_note"]

    def get_applicant(self, obj) -> dict:
        user = obj.applicant
        profile = getattr(user, "professional_profile", None)
        public = profile if profile is not None and is_publicly_visible(profile) else None
        return {
            "id": str(user.pk),
            "name": services.person_label(user),
            # Le téléphone n'est communiqué qu'une fois la candidature acceptée.
            "phone_number": user.phone_number if obj.status == AppStatus.ACCEPTED else None,
            "profile": {
                "slug": public.slug,
                "title": public.professional_title,
                "location": public_location_label(public),
                "availability": public.get_availability_status_display(),
                "reputation": reputation(public),
            }
            if public
            else None,
        }


class ApplyInputSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=3000, required=False, allow_blank=True, default="")


class JobDecisionSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class NoteSerializer(serializers.Serializer):
    recruiter_note = serializers.CharField(max_length=2000, allow_blank=True)


# --------------------------------------------------------------------------
# Recruteur public, professionnels disponibles
# --------------------------------------------------------------------------
class RecruiterPublicSerializer(serializers.ModelSerializer):
    verified = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    type_label = serializers.CharField(source="get_organization_type_display", read_only=True)

    class Meta:
        model = OrganizationProfile
        fields = [
            "slug",
            "organization_name",
            "type_label",
            "description",
            "logo",
            "website",
            "location_label",
            "verified",
        ]

    def get_verified(self, obj) -> bool:
        return obj.verification_status == OrganizationProfile.VerificationStatus.VERIFIED

    def get_logo(self, obj) -> str | None:
        from apps.profiles.serializers import absolute_url

        return absolute_url(request_of(self), obj.logo) if obj.logo else None

    def get_location_label(self, obj) -> str:
        return ", ".join(p for p in [obj.location.path_label if obj.location_id else "", obj.locality_details] if p)


class AvailableProfessionalSerializer(serializers.Serializer):
    """Carte publique d'un professionnel disponible : jamais de téléphone, d'e-mail ni de nom complet."""

    slug = serializers.CharField()
    name = serializers.CharField(source="public_name")
    title = serializers.CharField(source="professional_title")
    profession = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    availability = serializers.SerializerMethodField()
    reputation = serializers.SerializerMethodField()

    def get_profession(self, obj) -> str:
        return obj.main_profession.name if obj.main_profession_id else ""

    def get_location(self, obj) -> str:
        return public_location_label(obj)

    def get_availability(self, obj) -> dict:
        return {
            "status": obj.availability_status,
            "label": obj.get_availability_status_display(),
            "available_from": obj.available_from,
            "message": obj.availability_message,
        }

    def get_reputation(self, obj) -> dict:
        return reputation(obj)
