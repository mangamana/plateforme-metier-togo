"""
Sérialisation du module Formation.

Confidentialité : le catalogue public n'expose jamais le nom complet, le téléphone ni l'e-mail d'un formateur ;
le formateur voit le téléphone d'un apprenant seulement une fois la candidature acceptée.
"""

from rest_framework import serializers

from apps.accounts.serializers import PhoneNumberField
from apps.locations.models import Location
from apps.organizations.models import OrganizationMember, OrganizationProfile
from apps.professions.models import Profession, ProfessionCategory, Skill
from apps.profiles.reputation import reputation
from apps.profiles.serializers import absolute_url

from . import services
from .models import (
    AcquiredSkill,
    Training,
    TrainingApplication,
    TrainingAttendance,
    TrainingCertificate,
    TrainingModule,
    TrainingSession,
    trainer_public_name,
)

AppStatus = TrainingApplication.Status


def request_of(serializer):
    return serializer.context.get("request")


def user_of(serializer):
    request = request_of(serializer)
    return request.user if request is not None and request.user.is_authenticated else None


# --------------------------------------------------------------------------
# Référentiels
# --------------------------------------------------------------------------
class CategorySerializer(serializers.ModelSerializer):
    open_trainings = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = ProfessionCategory
        fields = ["id", "name", "slug", "icon", "open_trainings"]


# --------------------------------------------------------------------------
# Formations
# --------------------------------------------------------------------------
def provider_payload(training: Training, request=None) -> dict:
    if training.organization_id:
        org = training.organization
        return {
            "kind": "center",
            "name": org.organization_name,
            "slug": org.slug,
            "logo": absolute_url(request, org.logo) if org.logo else None,
            "verified": org.verification_status == OrganizationProfile.VerificationStatus.VERIFIED,
        }
    trainer = training.trainer
    return {
        "kind": "trainer",
        "name": trainer_public_name(trainer),
        "id": str(trainer.pk),
        "logo": None,
        "verified": False,
    }


class TrainingCardSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    profession = serializers.SerializerMethodField()
    provider = serializers.SerializerMethodField()
    location_label = serializers.SerializerMethodField()
    seats_left = serializers.SerializerMethodField()
    is_free = serializers.BooleanField(read_only=True)
    cover_image = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()
    level_label = serializers.CharField(source="get_level_display", read_only=True)
    training_type_label = serializers.CharField(source="get_training_type_display", read_only=True)
    modality_label = serializers.CharField(source="get_modality_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Training
        fields = [
            "id",
            "slug",
            "title",
            "category",
            "profession",
            "provider",
            "level",
            "level_label",
            "training_type",
            "training_type_label",
            "modality",
            "modality_label",
            "price",
            "is_free",
            "duration_hours",
            "duration_label",
            "start_date",
            "end_date",
            "registration_deadline",
            "capacity",
            "seats_left",
            "status",
            "status_label",
            "location_label",
            "cover_image",
            "skills",
            "published_at",
        ]

    def get_category(self, obj) -> dict:
        return {"id": obj.category_id, "name": obj.category.name}

    def get_profession(self, obj) -> dict | None:
        return {"id": obj.profession_id, "name": obj.profession.name} if obj.profession_id else None

    def get_provider(self, obj) -> dict:
        return provider_payload(obj, request_of(self))

    def get_location_label(self, obj) -> str:
        parts = [obj.location.path_label if obj.location_id else "", obj.locality_details]
        return ", ".join(p for p in parts if p)

    def get_seats_left(self, obj) -> int:
        taken = getattr(obj, "accepted_total", None)
        if taken is None:
            taken = services.accepted_count(obj)
        return max(obj.capacity - taken, 0)

    def get_cover_image(self, obj) -> str | None:
        return absolute_url(request_of(self), obj.cover_image) if obj.cover_image else None

    def get_skills(self, obj) -> list[str]:
        return [skill.name for skill in obj.skills.all()][:8]


class TrainingDetailSerializer(TrainingCardSerializer):
    images = serializers.SerializerMethodField()
    trainer = serializers.SerializerMethodField()
    center = serializers.SerializerMethodField()
    my_application = serializers.SerializerMethodField()
    apply_blocked_reason = serializers.SerializerMethodField()
    skills_detail = serializers.SerializerMethodField()

    class Meta(TrainingCardSerializer.Meta):
        fields = TrainingCardSerializer.Meta.fields + [
            "description",
            "objectives",
            "prerequisites",
            "program",
            "conditions",
            "address",
            "images",
            "trainer",
            "center",
            "my_application",
            "apply_blocked_reason",
            "skills_detail",
        ]

    def get_images(self, obj) -> list[str]:
        return [absolute_url(request_of(self), image.image) for image in obj.images.all()]

    def get_skills_detail(self, obj) -> list[dict]:
        return [{"id": skill.pk, "name": skill.name} for skill in obj.skills.all()]

    def get_trainer(self, obj) -> dict:
        trainer = obj.trainer
        profile = getattr(trainer, "trainer_profile", None)
        professional = getattr(trainer, "professional_profile", None)
        public_professional = professional if professional and professional.visibility_status == "PUBLISHED" else None
        return {
            "id": str(trainer.pk),
            "name": trainer_public_name(trainer),
            "presentation": profile.presentation if profile else "",
            "teaching_years": profile.teaching_years if profile else None,
            "professional_slug": public_professional.slug if public_professional else None,
            "reputation": reputation(public_professional) if public_professional else None,
        }

    def get_center(self, obj) -> dict | None:
        if not obj.organization_id:
            return None
        org = obj.organization
        return {"slug": org.slug, "name": org.organization_name, "description": org.description[:300]}

    def get_my_application(self, obj) -> dict | None:
        user = user_of(self)
        if user is None:
            return None
        application = obj.applications.filter(learner=user).first()
        return {"id": str(application.pk), "status": application.status} if application else None

    def get_apply_blocked_reason(self, obj) -> str | None:
        """Raison lisible pour laquelle on ne peut pas postuler (le serveur refusera de toute façon)."""
        from django.utils import timezone

        if obj.status == Training.Status.FULL:
            return "Cette formation est complète."
        if obj.status != Training.Status.PUBLISHED:
            return "Les inscriptions sont closes."
        today = timezone.localdate()
        if (obj.registration_deadline and today > obj.registration_deadline) or (
            obj.start_date and today > obj.start_date
        ):
            return "Les inscriptions sont closes."
        return None


class ManagedTrainingSerializer(TrainingDetailSerializer):
    accepted_total = serializers.IntegerField(read_only=True)
    pending_total = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()
    publication_errors = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    trainer_id = serializers.UUIDField(read_only=True)
    skill_ids = serializers.SerializerMethodField()
    location = serializers.PrimaryKeyRelatedField(read_only=True)
    open_reports = serializers.SerializerMethodField()

    class Meta(TrainingDetailSerializer.Meta):
        fields = TrainingDetailSerializer.Meta.fields + [
            "accepted_total",
            "pending_total",
            "allowed_actions",
            "publication_errors",
            "can_edit",
            "trainer_id",
            "status_note",
            "skill_ids",
            "location",
            "locality_details",
            "open_reports",
            "created_at",
            "updated_at",
        ]

    def get_pending_total(self, obj) -> int:
        return obj.applications.filter(status__in=(AppStatus.PENDING, AppStatus.UNDER_REVIEW)).count()

    def get_skill_ids(self, obj) -> list[int]:
        return [skill.pk for skill in obj.skills.all()]

    def get_open_reports(self, obj) -> int:
        return obj.reports.filter(status="OPEN").count()

    def get_can_edit(self, obj) -> bool:
        return services.can_edit(user_of(self), obj)

    def get_publication_errors(self, obj) -> dict:
        return services.publication_errors(obj) if obj.status == Training.Status.DRAFT else {}

    def get_allowed_actions(self, obj) -> list[str]:
        user, editor, S = user_of(self), self.get_can_edit(obj), Training.Status
        actions = []
        if editor:
            if obj.status in (S.DRAFT, S.PENDING_REVIEW, S.PUBLISHED, S.FULL, S.IN_PROGRESS):
                actions.append("edit")
            if obj.status == S.DRAFT:
                actions += ["publish", "delete", "archive"]
            if obj.status in (S.PENDING_REVIEW, S.PUBLISHED, S.FULL):
                actions.append("suspend")
            if obj.status in (S.PENDING_REVIEW, S.PUBLISHED, S.FULL, S.IN_PROGRESS):
                actions.append("cancel")
            if obj.status in (S.COMPLETED, S.CANCELLED):
                actions.append("archive")
        if services.can_manage(user, obj):
            if obj.status in (S.PUBLISHED, S.FULL):
                actions.append("start")
            if obj.status == S.IN_PROGRESS:
                actions.append("complete")
        return actions


class TrainingWriteSerializer(serializers.ModelSerializer):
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
    trainer = serializers.UUIDField(required=False)
    as_center = serializers.BooleanField(required=False, write_only=True, default=False)

    class Meta:
        model = Training
        fields = [
            "title",
            "description",
            "category",
            "profession",
            "skills",
            "objectives",
            "level",
            "prerequisites",
            "duration_label",
            "duration_hours",
            "training_type",
            "modality",
            "price",
            "capacity",
            "registration_deadline",
            "start_date",
            "end_date",
            "program",
            "address",
            "location",
            "locality_details",
            "conditions",
            "trainer",
            "as_center",
        ]
        extra_kwargs = {"description": {"required": False}}

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 5:
            raise serializers.ValidationError("Le titre doit comporter au moins 5 caractères.")
        return value

    def validate(self, attrs):
        current = self.instance

        def value(name):
            return attrs[name] if name in attrs else getattr(current, name, None)

        category, profession = value("category"), value("profession")
        if profession and category and profession.category_id != category.pk:
            raise serializers.ValidationError({"profession": ["Ce métier n'appartient pas à la catégorie choisie."]})
        start, end = value("start_date"), value("end_date")
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": ["La date de fin doit suivre la date de début."]})
        deadline = value("registration_deadline")
        if deadline and start and deadline > start:
            raise serializers.ValidationError(
                {"registration_deadline": ["La date limite d'inscription doit précéder le début."]}
            )
        if self.instance is None and not attrs.get("description"):
            attrs["description"] = ""
        return attrs


class TrainingReportSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=[("MISLEADING", ""), ("FRAUD", ""), ("INAPPROPRIATE", ""), ("OTHER", "")])
    details = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class TrainingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
class ApplicationCreateSerializer(serializers.Serializer):
    motivation = serializers.CharField(min_length=10, max_length=2000)
    experience = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")
    availability_note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate_motivation(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Expliquez votre motivation (10 caractères minimum).")
        return value


class TrainingDecisionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class RemarksSerializer(serializers.Serializer):
    trainer_remarks = serializers.CharField(max_length=2000, allow_blank=True)


class AcquiredSkillSerializer(serializers.ModelSerializer):
    skill_name = serializers.CharField(source="skill.name", read_only=True)
    training_title = serializers.CharField(source="training.title", read_only=True)
    provider_name = serializers.SerializerMethodField()
    level_label = serializers.CharField(source="get_level_display", read_only=True)

    class Meta:
        model = AcquiredSkill
        fields = [
            "id",
            "skill",
            "skill_name",
            "training",
            "training_title",
            "provider_name",
            "level",
            "level_label",
            "acquired_at",
            "is_public",
        ]

    def get_provider_name(self, obj) -> str:
        return obj.training.provider_name


class ApplicationSerializer(serializers.ModelSerializer):
    """Vue de l'apprenant (et base de la vue du formateur)."""

    training = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    progress = serializers.SerializerMethodField()
    certificate_id = serializers.SerializerMethodField()
    acquired_skills = AcquiredSkillSerializer(many=True, read_only=True)
    waitlist_position = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = TrainingApplication
        fields = [
            "id",
            "training",
            "status",
            "status_label",
            "motivation",
            "experience",
            "availability_note",
            "decision_note",
            "trainer_remarks",
            "decided_at",
            "completed_at",
            "progress",
            "certificate_id",
            "acquired_skills",
            "waitlist_position",
            "allowed_actions",
            "created_at",
            "updated_at",
        ]

    def get_training(self, obj) -> dict:
        t = obj.training
        return {
            "id": str(t.pk),
            "title": t.title,
            "slug": t.slug,
            "status": t.status,
            "status_label": t.get_status_display(),
            "provider_name": t.provider_name,
            "start_date": t.start_date,
            "end_date": t.end_date,
            "modality": t.modality,
            "duration_hours": t.duration_hours,
        }

    def get_progress(self, obj) -> dict | None:
        return services.progress_of(obj) if obj.status == AppStatus.ACCEPTED else None

    def get_certificate_id(self, obj) -> str | None:
        certificate = getattr(obj, "certificate", None)
        return str(certificate.pk) if certificate else None

    def get_waitlist_position(self, obj) -> int | None:
        if obj.status != AppStatus.WAITLISTED:
            return None
        return obj.training.applications.filter(status=AppStatus.WAITLISTED, created_at__lt=obj.created_at).count() + 1

    def get_allowed_actions(self, obj) -> list[str]:
        user = user_of(self)
        actions = []
        if user is None:
            return actions
        T = Training.Status
        if (
            obj.learner_id == user.pk
            and obj.status in services.ACTIVE_APPLICATION
            and obj.training.status not in (T.IN_PROGRESS, T.COMPLETED)
        ):
            actions.append("cancel")
        if services.can_manage(user, obj.training):
            from .services import TRANSITIONS

            if obj.training.status in (T.PUBLISHED, T.FULL):
                actions += sorted(TRANSITIONS.get(obj.status, set()))
            if obj.status == AppStatus.ACCEPTED and obj.training.status in (T.IN_PROGRESS, T.COMPLETED):
                actions.append("complete")
                if obj.completed_at is not None and getattr(obj, "certificate", None) is None:
                    actions.append("issue_certificate")
        return actions


class ManagerApplicationSerializer(ApplicationSerializer):
    learner = serializers.SerializerMethodField()
    attendance = serializers.SerializerMethodField()

    class Meta(ApplicationSerializer.Meta):
        fields = ApplicationSerializer.Meta.fields + ["learner", "attendance"]

    def get_learner(self, obj) -> dict:
        user = obj.learner
        return {
            "id": str(user.pk),
            "name": f"{user.first_name} {user.last_name}".strip() or user.display_name,
            # Le numéro n'est communiqué qu'une fois la candidature acceptée.
            "phone_number": user.phone_number if obj.status == AppStatus.ACCEPTED else None,
        }

    def get_attendance(self, obj) -> dict:
        return services.attendance_summary(obj)


# --------------------------------------------------------------------------
# Modules, séances, présences
# --------------------------------------------------------------------------
class ModuleSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    completed = serializers.SerializerMethodField()

    class Meta:
        model = TrainingModule
        fields = [
            "id",
            "title",
            "description",
            "objectives",
            "position",
            "estimated_minutes",
            "resources",
            "status",
            "status_label",
            "completed",
        ]
        read_only_fields = ["position"]

    def get_completed(self, obj) -> bool | None:
        """Pour un apprenant : ce module est-il terminé pour lui ?"""
        application = self.context.get("application")
        return obj.progress.filter(application=application).exists() if application is not None else None


class MarkModuleSerializer(serializers.Serializer):
    application = serializers.UUIDField()
    module = serializers.UUIDField()
    completed = serializers.BooleanField(default=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class ReorderSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)


class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainingSession
        fields = ["id", "date", "start_time", "end_time", "title"]


class AttendanceRecordSerializer(serializers.Serializer):
    application = serializers.UUIDField()
    status = serializers.ChoiceField(choices=TrainingAttendance.Status.choices)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class AttendanceInputSerializer(serializers.Serializer):
    session = serializers.UUIDField()
    records = AttendanceRecordSerializer(many=True, allow_empty=False)


class CompleteApplicationSerializer(serializers.Serializer):
    class SkillItem(serializers.Serializer):
        skill = serializers.PrimaryKeyRelatedField(queryset=Skill.objects.filter(is_active=True, status="VALIDATED"))
        level = serializers.ChoiceField(
            choices=AcquiredSkill.Level.choices, required=False, allow_blank=True, default=""
        )

    skills = SkillItem(many=True, required=False, default=list)


class SkillVisibilitySerializer(serializers.Serializer):
    is_public = serializers.BooleanField()


# --------------------------------------------------------------------------
# Attestations
# --------------------------------------------------------------------------
class CertificateSerializer(serializers.ModelSerializer):
    training_title = serializers.CharField(source="snapshot.training_title", read_only=True)
    provider_name = serializers.CharField(source="snapshot.provider_name", read_only=True)
    learner_name = serializers.CharField(source="snapshot.learner_name", read_only=True)
    is_valid = serializers.BooleanField(read_only=True)
    download_path = serializers.SerializerMethodField()

    class Meta:
        model = TrainingCertificate
        fields = [
            "id",
            "code",
            "issued_at",
            "training_title",
            "provider_name",
            "learner_name",
            "snapshot",
            "is_valid",
            "revoked_at",
            "download_path",
        ]

    def get_download_path(self, obj) -> str:
        return f"/training-certificates/{obj.pk}/download/"


class CertificateIssueSerializer(serializers.Serializer):
    application = serializers.UUIDField()


# --------------------------------------------------------------------------
# Centres et formateurs publics
# --------------------------------------------------------------------------
class CenterSerializer(serializers.ModelSerializer):
    open_trainings = serializers.IntegerField(read_only=True, default=0)
    location_label = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()
    verified = serializers.SerializerMethodField()
    trainers = serializers.SerializerMethodField()

    class Meta:
        model = OrganizationProfile
        fields = [
            "id",
            "slug",
            "organization_name",
            "description",
            "logo",
            "cover_image",
            "phone_number",
            "email",
            "website",
            "address",
            "location_label",
            "open_trainings",
            "verified",
            "trainers",
        ]

    def get_location_label(self, obj) -> str:
        return ", ".join(p for p in [obj.location.path_label if obj.location_id else "", obj.locality_details] if p)

    def get_logo(self, obj) -> str | None:
        return absolute_url(request_of(self), obj.logo) if obj.logo else None

    def get_cover_image(self, obj) -> str | None:
        return absolute_url(request_of(self), obj.cover_image) if obj.cover_image else None

    def get_verified(self, obj) -> bool:
        return obj.verification_status == OrganizationProfile.VerificationStatus.VERIFIED

    def get_trainers(self, obj) -> list[dict]:
        members = obj.members.filter(status=OrganizationMember.Status.ACTIVE).select_related("user")
        return [{"id": str(m.user_id), "name": trainer_public_name(m.user)} for m in members]


class MemberSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    organization_name = serializers.CharField(source="organization.organization_name", read_only=True)

    class Meta:
        model = OrganizationMember
        fields = ["id", "name", "status", "status_label", "organization_name", "created_at"]

    def get_name(self, obj) -> str:
        return f"{obj.user.first_name} {obj.user.last_name}".strip()


class InviteSerializer(serializers.Serializer):
    phone_number = PhoneNumberField()


class TrainerPublicSerializer(serializers.Serializer):
    """Page publique d'un formateur indépendant (jamais de téléphone ni d'e-mail)."""

    id = serializers.CharField()
    name = serializers.CharField()
    presentation = serializers.CharField()
    teaching_years = serializers.IntegerField(allow_null=True)
    teaching_experience = serializers.CharField()
    domains = serializers.ListField(child=serializers.CharField())
    formats = serializers.ListField(child=serializers.CharField())
    professional_slug = serializers.CharField(allow_null=True)
    reputation = serializers.DictField(allow_null=True)
    trainings = serializers.ListField()
