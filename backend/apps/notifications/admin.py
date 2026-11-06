from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Consultation en lecture seule (suivi technique) ; aucune modification."""

    list_display = ("created_at", "type", "title", "user", "read_at", "channels_sent")
    list_filter = ("type",)
    search_fields = ("title", "user__phone_number")
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in Notification._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
