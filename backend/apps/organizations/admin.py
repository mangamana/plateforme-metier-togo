from django.contrib import admin

from . import services
from .models import OrganizationProfile

Status = OrganizationProfile.VerificationStatus


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    list_display = ("organization_name", "organization_type", "owner", "verification_status", "is_active", "created_at")
    list_filter = ("organization_type", "verification_status", "is_active")
    search_fields = ("organization_name", "owner__phone_number", "registration_number")
    readonly_fields = ("owner", "slug", "verification_status", "created_at", "updated_at")
    actions = ["mark_verified", "mark_rejected", "mark_unverified"]

    # Le statut de vérification ne change que par ces actions, toutes journalisées.
    def _set_status(self, request, queryset, status):
        for organization in queryset:
            services.set_verification_status(organization, status, request.user)

    @admin.action(description="Marquer comme vérifiée (pièces contrôlées)")
    def mark_verified(self, request, queryset):
        self._set_status(request, queryset, Status.VERIFIED)

    @admin.action(description="Marquer comme non confirmée")
    def mark_rejected(self, request, queryset):
        self._set_status(request, queryset, Status.REJECTED)

    @admin.action(description="Remettre à « Non vérifiée »")
    def mark_unverified(self, request, queryset):
        self._set_status(request, queryset, Status.UNVERIFIED)
