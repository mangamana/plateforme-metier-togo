"""
Administration des formations : validation des publications, modération, suivi des candidatures et des
attestations (lecture seule pour les données d'apprenants ; les décisions passent par les actions journalisées).
"""

from django.contrib import admin, messages
from django.db.models import Count, Q
from django.utils import timezone

from apps.administration.services import record
from apps.organizations.models import OrganizationMember
from apps.services.exceptions import InvalidTransition

from . import services
from .models import (
    AcquiredSkill,
    ModuleProgress,
    Training,
    TrainingApplication,
    TrainingAttendance,
    TrainingCertificate,
    TrainingImage,
    TrainingModule,
    TrainingReport,
    TrainingSession,
)


class ReadOnlyMixin:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ModuleInline(admin.TabularInline):
    model = TrainingModule
    extra = 0
    fields = ("position", "title", "status", "estimated_minutes")


class ImageInline(admin.TabularInline):
    model = TrainingImage
    extra = 0


@admin.register(Training)
class TrainingAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "provider_label",
        "category",
        "status",
        "start_date",
        "capacity",
        "accepted",
        "price",
        "open_reports",
    )
    list_filter = ("status", "category", "level", "modality", "training_type", "organization")
    search_fields = ("title", "description", "trainer__phone_number", "organization__organization_name")
    date_hierarchy = "created_at"
    autocomplete_fields = ("skills",)
    readonly_fields = ("slug", "owner", "organization", "published_at", "created_at", "updated_at")
    inlines = [ModuleInline, ImageInline]
    actions = ["approve", "send_back", "cancel_trainings", "archive_trainings"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("category", "organization", "trainer")
            .annotate(
                _accepted=Count("applications", filter=Q(applications__status="ACCEPTED"), distinct=True),
                _reports=Count("reports", filter=Q(reports__status="OPEN"), distinct=True),
            )
        )

    @admin.display(description="Formateur / centre")
    def provider_label(self, obj):
        return obj.provider_name

    @admin.display(description="Acceptés", ordering="_accepted")
    def accepted(self, obj):
        return obj._accepted

    @admin.display(description="Signalements ouverts", ordering="_reports")
    def open_reports(self, obj):
        return obj._reports

    def _each(self, request, queryset, func, success):
        done = 0
        for training in queryset:
            try:
                func(training)
                done += 1
            except Exception as exc:  # noqa: BLE001 - message d'erreur métier affiché à l'administrateur
                self.message_user(request, f"« {training.title} » : {getattr(exc, 'detail', exc)}", messages.WARNING)
        if done:
            self.message_user(request, f"{done} formation(s) {success}.", messages.SUCCESS)

    @admin.action(description="Valider la publication (formations en attente)")
    def approve(self, request, queryset):
        self._each(request, queryset, lambda t: services.approve(t, request.user), "publiée(s)")

    @admin.action(description="Renvoyer en brouillon pour correction")
    def send_back(self, request, queryset):
        self._each(
            request,
            queryset,
            lambda t: services.reject_review(t, request.user, "À corriger avant publication."),
            "renvoyée(s) en brouillon",
        )

    @admin.action(description="Annuler les formations sélectionnées (abusives ou frauduleuses)")
    def cancel_trainings(self, request, queryset):
        def cancel(training):
            if training.status not in (
                Training.Status.PENDING_REVIEW,
                Training.Status.PUBLISHED,
                Training.Status.FULL,
                Training.Status.IN_PROGRESS,
            ):
                raise InvalidTransition("Non annulable dans cet état.")
            training.status, training.status_note = Training.Status.CANCELLED, "Annulée par l'administration."
            training.save(update_fields=["status", "status_note", "updated_at"])
            record("training.cancelled_by_admin", target=training, actor=request.user)

        self._each(request, queryset, cancel, "annulée(s)")

    @admin.action(description="Archiver les formations sélectionnées")
    def archive_trainings(self, request, queryset):
        queryset.filter(
            status__in=(Training.Status.COMPLETED, Training.Status.CANCELLED, Training.Status.DRAFT)
        ).update(status=Training.Status.ARCHIVED)


@admin.register(TrainingApplication)
class TrainingApplicationAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("created_at", "training", "learner", "status", "completed_at")
    list_filter = ("status",)
    search_fields = ("training__title", "learner__phone_number")
    date_hierarchy = "created_at"


@admin.register(TrainingModule)
class TrainingModuleAdmin(admin.ModelAdmin):
    list_display = ("title", "training", "position", "status")
    list_filter = ("status",)
    search_fields = ("title", "training__title")


@admin.register(ModuleProgress)
class ModuleProgressAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("module", "application", "completed_at", "completed_by")


@admin.register(TrainingSession)
class TrainingSessionAdmin(admin.ModelAdmin):
    list_display = ("training", "date", "start_time", "title")
    date_hierarchy = "date"


@admin.register(TrainingAttendance)
class TrainingAttendanceAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("session", "application", "status", "recorded_by")
    list_filter = ("status",)


@admin.register(AcquiredSkill)
class AcquiredSkillAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("skill", "learner", "training", "level", "acquired_at", "is_public")
    list_filter = ("level", "is_public")
    search_fields = ("skill__name", "learner__phone_number", "training__title")


@admin.register(TrainingCertificate)
class TrainingCertificateAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("code", "learner_name", "training_title", "issued_at", "is_valid")
    search_fields = ("code", "snapshot")
    actions = ["revoke"]

    @admin.display(description="Apprenant")
    def learner_name(self, obj):
        return obj.snapshot.get("learner_name")

    @admin.display(description="Formation")
    def training_title(self, obj):
        return obj.snapshot.get("training_title")

    @admin.display(boolean=True, description="Valide")
    def is_valid(self, obj):
        return obj.is_valid

    @admin.action(description="Révoquer les attestations sélectionnées (fraude, erreur)")
    def revoke(self, request, queryset):
        for certificate in queryset.filter(revoked_at__isnull=True):
            services.revoke_certificate(certificate, request.user, "Révoquée par l'administration.")


@admin.register(TrainingReport)
class TrainingReportAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("created_at", "training", "reporter", "reason", "status")
    list_filter = ("status", "reason")
    actions = ["mark_reviewed", "dismiss", "cancel_reported"]

    def _close(self, request, queryset, status):
        for report in queryset.filter(status=TrainingReport.Status.OPEN):
            report.status, report.handled_by, report.handled_at = status, request.user, timezone.now()
            report.save(update_fields=["status", "handled_by", "handled_at"])
            record("training_report.closed", target=report, actor=request.user, status=status)

    @admin.action(description="Marquer comme traités")
    def mark_reviewed(self, request, queryset):
        self._close(request, queryset, TrainingReport.Status.REVIEWED)

    @admin.action(description="Classer sans suite")
    def dismiss(self, request, queryset):
        self._close(request, queryset, TrainingReport.Status.DISMISSED)

    @admin.action(description="Annuler les formations signalées et clore")
    def cancel_reported(self, request, queryset):
        for report in queryset.filter(status=TrainingReport.Status.OPEN).select_related("training"):
            training = report.training
            if training.status in (
                Training.Status.PENDING_REVIEW,
                Training.Status.PUBLISHED,
                Training.Status.FULL,
                Training.Status.IN_PROGRESS,
            ):
                training.status, training.status_note = (
                    Training.Status.CANCELLED,
                    "Annulée par l'administration après signalement.",
                )
                training.save(update_fields=["status", "status_note", "updated_at"])
                record("training.cancelled_by_admin", target=training, actor=request.user, report=report.pk)
        self._close(request, queryset, TrainingReport.Status.REVIEWED)


@admin.register(OrganizationMember)
class OrganizationMemberAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("organization", "user", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("organization__organization_name", "user__phone_number")
