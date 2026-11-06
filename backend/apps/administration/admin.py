from django.contrib import admin

from .models import AuditLog, ContentReport, PlatformSetting, VerificationRequest


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "target_label", "actor", "ip_address")
    list_filter = ("action", "target_type")
    search_fields = ("target_label", "target_id", "actor__phone_number")
    date_hierarchy = "created_at"

    # Journal en lecture seule : aucune création, modification ni suppression.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PlatformSetting)
class PlatformSettingAdmin(admin.ModelAdmin):
    """Modification réservée aux super-administrateurs (voie normale : le Super Dashboard, avec mot de passe)."""

    def has_add_permission(self, request):
        return not PlatformSetting.objects.exists() and request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(VerificationRequest)
class VerificationRequestAdmin(admin.ModelAdmin):
    """Consultation seule : les décisions passent par le Super Dashboard (historique et notifications)."""

    list_display = ("created_at", "kind", "applicant", "status", "reviewer")
    list_filter = ("kind", "status")
    search_fields = ("applicant__phone_number", "applicant__first_name", "applicant__last_name")
    exclude = ("target_key",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ContentReport)
class ContentReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "target_type", "target_label", "category", "status", "priority", "assigned_to")
    list_filter = ("status", "priority", "category", "target_type")
    search_fields = ("target_label", "reporter__phone_number")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
