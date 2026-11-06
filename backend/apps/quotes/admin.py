from django.contrib import admin
from django.utils import timezone

from apps.administration.services import record

from .models import Proposal


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    """Consultation en lecture seule ; retrait d'une proposition abusive journalisé."""

    list_display = ("request", "professional", "amount", "delay_days", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("request__title", "professional__slug", "description")
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in Proposal._meta.fields]
    exclude = ("attachment",)
    actions = ["withdraw_abusive"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Retirer (contenu abusif)")
    def withdraw_abusive(self, request, queryset):
        for proposal in queryset.filter(status=Proposal.Status.PENDING):
            proposal.status = Proposal.Status.WITHDRAWN
            proposal.decided_at = timezone.now()
            proposal.decision_note = "Retirée par la modération"
            proposal.save(update_fields=["status", "decided_at", "decision_note", "updated_at"])
            record("proposal.moderated", target=proposal, actor=request.user)
