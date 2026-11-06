"""
Administration des demandes : consultation, statistiques principales et retrait des contenus abusifs.
Le contenu des utilisateurs n'est jamais modifiable ici.
"""

from django.contrib import admin
from django.db.models import Avg, Count

from . import services
from .models import ServiceRequest, ServiceRequestEvent


class EventInline(admin.TabularInline):
    model = ServiceRequestEvent
    fields = ("created_at", "event", "from_status", "to_status", "actor", "note")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "client", "category", "status", "urgency", "budget_min", "budget_max", "published_at")
    list_filter = ("status", "urgency", "category")
    search_fields = ("title", "description", "client__phone_number")
    date_hierarchy = "created_at"
    inlines = [EventInline]
    actions = ["remove_abusive"]
    readonly_fields = [f.name for f in ServiceRequest._meta.fields if f.name != "moderation_note"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Retirer (contenu abusif) : annule la demande, journalise et prévient le client")
    def remove_abusive(self, request, queryset):
        for item in queryset:
            services.moderate_remove(item, request.user, item.moderation_note or "Contenu abusif")

    def changelist_view(self, request, extra_context=None):
        from apps.messaging.models import Conversation, UserReport
        from apps.quotes.models import Proposal
        from apps.reviews.models import Review, ReviewReport

        by_status = dict(ServiceRequest.objects.values_list("status").annotate(n=Count("pk")))
        reviews = Review.objects.filter(status="PUBLISHED").aggregate(n=Count("pk"), avg=Avg("rating_overall"))
        stats = [
            ("Demandes", ServiceRequest.objects.count()),
            *[(label, by_status.get(code, 0)) for code, label in ServiceRequest.Status.choices],
            ("Propositions", Proposal.objects.count()),
            ("Propositions acceptées", Proposal.objects.filter(status="ACCEPTED").count()),
            ("Conversations", Conversation.objects.count()),
            ("Avis publiés", reviews["n"]),
            ("Note moyenne", f"{reviews['avg']:.2f} / 5" if reviews["avg"] else "—"),
            ("Signalements d'utilisateurs à traiter", UserReport.objects.filter(status="OPEN").count()),
            ("Signalements d'avis à traiter", ReviewReport.objects.filter(status="OPEN").count()),
        ]
        return super().changelist_view(request, {**(extra_context or {}), "stats": stats})
