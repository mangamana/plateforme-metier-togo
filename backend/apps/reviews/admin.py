from django.contrib import admin
from django.utils import timezone

from apps.administration.services import record

from . import services
from .models import Review, ReviewReport


class ReportInline(admin.TabularInline):
    model = ReviewReport
    fields = ("created_at", "reporter", "reason", "details", "status")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """Modération : masquer ou rétablir un avis (motif saisi dans la fiche), jamais le modifier."""

    list_display = ("professional", "rating_overall", "status", "author", "created_at", "open_reports")
    list_filter = ("status", "rating_overall")
    search_fields = ("professional__slug", "comment", "author__phone_number")
    date_hierarchy = "created_at"
    inlines = [ReportInline]
    readonly_fields = [f.name for f in Review._meta.fields if f.name != "moderation_reason"]
    actions = ["hide", "restore"]

    @admin.display(description="Signalements à traiter")
    def open_reports(self, obj):
        return obj.reports.filter(status="OPEN").count()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Masquer les avis (retirés de la moyenne et de la page publique)")
    def hide(self, request, queryset):
        for review in queryset:
            services.set_visibility(review, request.user, True, review.moderation_reason or "Avis non conforme")

    @admin.action(description="Rétablir les avis")
    def restore(self, request, queryset):
        for review in queryset:
            services.set_visibility(review, request.user, False, review.moderation_reason)


@admin.register(ReviewReport)
class ReviewReportAdmin(admin.ModelAdmin):
    list_display = ("review", "reason", "reporter", "status", "created_at")
    list_filter = ("status", "reason")
    readonly_fields = ("review", "reporter", "reason", "details", "status", "handled_by", "handled_at", "created_at")
    actions = ["mark_reviewed", "dismiss", "hide_review_and_close"]

    def has_add_permission(self, request):
        return False

    def _close(self, request, queryset, status):
        for report in queryset.filter(status=ReviewReport.Status.OPEN):
            report.status, report.handled_by, report.handled_at = status, request.user, timezone.now()
            report.save(update_fields=["status", "handled_by", "handled_at"])
            record("review_report.closed", target=report, actor=request.user, status=status)

    @admin.action(description="Marquer comme traités")
    def mark_reviewed(self, request, queryset):
        self._close(request, queryset, ReviewReport.Status.REVIEWED)

    @admin.action(description="Classer sans suite")
    def dismiss(self, request, queryset):
        self._close(request, queryset, ReviewReport.Status.DISMISSED)

    @admin.action(description="Masquer l'avis signalé et clore les signalements")
    def hide_review_and_close(self, request, queryset):
        for report in queryset.filter(status=ReviewReport.Status.OPEN).select_related("review"):
            services.set_visibility(report.review, request.user, True, f"Signalement : {report.get_reason_display()}")
        self._close(request, queryset, ReviewReport.Status.REVIEWED)
