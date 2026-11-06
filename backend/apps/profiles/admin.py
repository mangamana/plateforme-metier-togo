"""
Administration des profils. Les décisions sensibles (suspension, vérification d'une
qualification, traitement d'un signalement) passent par des actions journalisées.
"""

from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from apps.administration.services import record

from . import services
from .models import (
    Language,
    ProfessionalProfile,
    ProfessionalQualification,
    ProfessionalSkill,
    ProfileReport,
    ServiceArea,
    TrainerProfile,
)

QualStatus = ProfessionalQualification.VerificationStatus


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "display_order")
    list_editable = ("is_active", "display_order")
    search_fields = ("name", "code")


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class SkillInline(ReadOnlyInline):
    model = ProfessionalSkill
    fields = ("skill", "level", "years_of_practice", "is_primary")
    readonly_fields = fields


class QualificationInline(ReadOnlyInline):
    model = ProfessionalQualification
    fields = ("title", "issuing_organization", "verification_status", "document_link")
    readonly_fields = fields

    @admin.display(description="Justificatif")
    def document_link(self, obj):
        if not obj.document:
            return "—"
        return format_html(
            '<a href="/api/v1/profiles/qualifications/{}/document/">Télécharger (journalisé)</a>', obj.pk
        )


class ServiceAreaInline(ReadOnlyInline):
    model = ServiceArea
    fields = ("location", "radius_km")
    readonly_fields = fields


@admin.register(ProfessionalProfile)
class ProfessionalProfileAdmin(admin.ModelAdmin):
    list_display = (
        "slug",
        "user",
        "main_profession",
        "region",
        "visibility_status",
        "profile_completion_percentage",
        "updated_at",
    )
    list_filter = ("visibility_status", "main_profession__category", "region", "availability_status")
    search_fields = ("slug", "user__phone_number", "user__first_name", "user__last_name", "professional_title")
    readonly_fields = (
        "user",
        "slug",
        "visibility_status",
        "published_at",
        "suspension_reason",
        "profile_completion_percentage",
        "created_at",
        "updated_at",
    )
    exclude = ("other_professions", "specialties")
    inlines = [SkillInline, QualificationInline, ServiceAreaInline]
    actions = ["suspend_profiles", "restore_profiles"]

    @admin.action(description="Suspendre (le profil n'est plus visible publiquement)")
    def suspend_profiles(self, request, queryset):
        for profile in queryset.exclude(visibility_status=ProfessionalProfile.Visibility.SUSPENDED):
            services.suspend(profile, request.user, "Suspendu par l'administration")

    @admin.action(description="Lever la suspension (retour en brouillon)")
    def restore_profiles(self, request, queryset):
        for profile in queryset.filter(visibility_status=ProfessionalProfile.Visibility.SUSPENDED):
            services.restore(profile, request.user)


@admin.register(ProfessionalQualification)
class QualificationAdmin(admin.ModelAdmin):
    list_display = ("title", "profile", "issuing_organization", "verification_status", "has_document", "created_at")
    list_filter = ("verification_status",)
    search_fields = ("title", "issuing_organization", "profile__slug")
    readonly_fields = (
        "profile",
        "title",
        "issuing_organization",
        "description",
        "issue_date",
        "expiry_date",
        "document_name",
        "verification_status",
        "verified_by",
        "verified_at",
        "created_at",
    )
    exclude = ("document",)
    actions = ["mark_verified", "mark_rejected", "mark_declared"]

    @admin.display(boolean=True, description="Justificatif")
    def has_document(self, obj):
        return bool(obj.document)

    def _set_status(self, request, queryset, status):
        for qualification in queryset:
            qualification.verification_status = status
            qualification.verified_by = request.user if status == QualStatus.VERIFIED else None
            qualification.verified_at = timezone.now() if status == QualStatus.VERIFIED else None
            qualification.save(update_fields=["verification_status", "verified_by", "verified_at"])
            record("qualification.verification_status", target=qualification, actor=request.user, new=status)

    @admin.action(description="Marquer comme vérifiée (justificatif contrôlé)")
    def mark_verified(self, request, queryset):
        self._set_status(request, queryset, QualStatus.VERIFIED)

    @admin.action(description="Marquer comme non confirmée")
    def mark_rejected(self, request, queryset):
        self._set_status(request, queryset, QualStatus.REJECTED)

    @admin.action(description="Remettre en « Déclarée »")
    def mark_declared(self, request, queryset):
        self._set_status(request, queryset, QualStatus.DECLARED)


@admin.register(ProfileReport)
class ProfileReportAdmin(admin.ModelAdmin):
    list_display = ("profile", "reason", "reporter", "status", "created_at")
    list_filter = ("status", "reason")
    search_fields = ("profile__slug", "reporter__phone_number", "details")
    readonly_fields = ("profile", "reporter", "reason", "details", "status", "handled_by", "handled_at", "created_at")
    actions = ["mark_reviewed", "dismiss", "suspend_reported_profiles"]

    def _close(self, request, queryset, status):
        for report in queryset.filter(status=ProfileReport.Status.OPEN):
            report.status = status
            report.handled_by = request.user
            report.handled_at = timezone.now()
            report.save(update_fields=["status", "handled_by", "handled_at"])
            record("profile_report.closed", target=report, actor=request.user, status=status)

    @admin.action(description="Marquer comme traités")
    def mark_reviewed(self, request, queryset):
        self._close(request, queryset, ProfileReport.Status.REVIEWED)

    @admin.action(description="Classer sans suite")
    def dismiss(self, request, queryset):
        self._close(request, queryset, ProfileReport.Status.DISMISSED)

    @admin.action(description="Suspendre les profils signalés et clore les signalements")
    def suspend_reported_profiles(self, request, queryset):
        for report in queryset.filter(status=ProfileReport.Status.OPEN).select_related("profile"):
            services.suspend(report.profile, request.user, f"Signalement : {report.get_reason_display()}")
        self._close(request, queryset, ProfileReport.Status.REVIEWED)


@admin.register(TrainerProfile)
class TrainerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "teaching_years", "created_at")
    search_fields = ("user__phone_number", "user__last_name")
    filter_horizontal = ("domains_of_training", "languages")
