"""Administration des offres et missions : validation, suspension des offres frauduleuses, suivi."""

from django.contrib import admin, messages
from django.db.models import Count

from . import services
from .models import Interview, JobApplication, Opportunity


class ReadOnlyMixin:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "kind",
        "opportunity_type",
        "poster",
        "status",
        "is_urgent",
        "applications_count",
        "published_at",
    )
    list_filter = ("kind", "status", "opportunity_type", "work_mode", "is_urgent", "category")
    search_fields = ("title", "description", "owner__phone_number", "organization__organization_name")
    date_hierarchy = "created_at"
    readonly_fields = (
        "slug",
        "kind",
        "owner",
        "organization",
        "published_at",
        "suspended_by_admin",
        "created_at",
        "updated_at",
    )
    autocomplete_fields = ("skills",)
    actions = ["approve", "send_back", "suspend_offers", "restore_offers"]

    def get_queryset(self, request):
        return (
            super().get_queryset(request).select_related("owner", "organization").annotate(_apps=Count("applications"))
        )

    @admin.display(description="Recruteur")
    def poster(self, obj):
        return services.poster_name(obj)

    @admin.display(description="Candidatures", ordering="_apps")
    def applications_count(self, obj):
        return obj._apps

    def _each(self, request, queryset, func, success):
        done = 0
        for opportunity in queryset:
            try:
                func(opportunity)
                done += 1
            except Exception as exc:  # noqa: BLE001 - message métier affiché à l'administrateur
                self.message_user(request, f"« {opportunity.title} » : {getattr(exc, 'detail', exc)}", messages.WARNING)
        if done:
            self.message_user(request, f"{done} offre(s) {success}.", messages.SUCCESS)

    @admin.action(description="Valider la publication (offres en attente)")
    def approve(self, request, queryset):
        self._each(request, queryset, lambda o: services.approve(o, request.user), "publiée(s)")

    @admin.action(description="Renvoyer en brouillon pour correction")
    def send_back(self, request, queryset):
        self._each(
            request,
            queryset,
            lambda o: services.reject_review(o, request.user, "À corriger avant publication."),
            "renvoyée(s)",
        )

    @admin.action(description="Suspendre (offre suspecte ou frauduleuse)")
    def suspend_offers(self, request, queryset):
        self._each(
            request,
            queryset,
            lambda o: services.admin_suspend(o, request.user, "Suspendue par l'administration."),
            "suspendue(s)",
        )

    @admin.action(description="Remettre en ligne les offres suspendues par l'administration")
    def restore_offers(self, request, queryset):
        self._each(request, queryset, lambda o: services.admin_restore(o, request.user), "rétablie(s)")


@admin.register(JobApplication)
class JobApplicationAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("created_at", "opportunity", "applicant", "status")
    list_filter = ("status", "opportunity__kind")
    search_fields = ("opportunity__title", "applicant__phone_number")
    date_hierarchy = "created_at"
    exclude = ("cv_file", "recruiter_note")  # documents et notes privés : jamais affichés dans l'administration


@admin.register(Interview)
class InterviewAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("scheduled_at", "application", "mode", "status")
    list_filter = ("status", "mode")
    date_hierarchy = "scheduled_at"
