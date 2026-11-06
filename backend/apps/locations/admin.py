from django.contrib import admin

from .models import Location


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "location_type", "parent", "code", "country_code", "is_active", "source")
    list_filter = ("location_type", "is_active", "country_code")
    search_fields = ("name", "code")
    autocomplete_fields = ("parent",)
    readonly_fields = ("created_at", "updated_at")
    actions = ["deactivate", "activate"]

    @admin.action(description="Désactiver les localités sélectionnées")
    def deactivate(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Réactiver les localités sélectionnées")
    def activate(self, request, queryset):
        queryset.update(is_active=True)

    def has_delete_permission(self, request, obj=None):
        # Une localité référencée ne peut pas être supprimée (PROTECT) ; on désactive plutôt.
        return request.user.is_superuser
