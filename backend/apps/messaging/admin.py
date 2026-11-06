"""
Administration de la messagerie.

Confidentialité : la liste des conversations n'affiche QUE des métadonnées (participants, demande,
nombre de messages). Le contenu des messages n'est consultable que pour une conversation faisant
l'objet d'un signalement ouvert (procédure autorisée), par un administrateur, et chaque consultation
est inscrite au journal d'audit.
"""

from django.contrib import admin
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.administration.services import record

from .models import Conversation, UserBlock, UserReport


class ReadOnlyMixin:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Conversation)
class ConversationAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("id", "context", "participants_list", "messages_count", "open_reports", "last_message_at")
    search_fields = ("request__title", "job_application__opportunity__title", "participants__user__phone_number")
    date_hierarchy = "created_at"
    fields = ("context", "participants_list", "messages_count", "last_message_at", "created_at", "examine")
    readonly_fields = fields

    @admin.display(description="Contexte")
    def context(self, obj):
        if obj.job_application_id:
            return f"Candidature : {obj.job_application.opportunity.title}"
        return f"Demande : {obj.request.title}" if obj.request_id else "—"

    @admin.display(description="Participants")
    def participants_list(self, obj):
        return ", ".join(str(p.user) for p in obj.participants.select_related("user"))

    @admin.display(description="Messages")
    def messages_count(self, obj):
        return obj.messages.count()

    @admin.display(description="Signalements ouverts")
    def open_reports(self, obj):
        return obj.reports.filter(status="OPEN").count()

    @admin.display(description="Contenu")
    def examine(self, obj):
        if not obj.reports.filter(status="OPEN").exists():
            return "Contenu privé : consultable uniquement si la conversation fait l'objet d'un signalement ouvert."
        url = reverse("admin:messaging_conversation_messages", args=[obj.pk])
        return format_html('<a href="{}">Examiner les messages (procédure de signalement, journalisé)</a>', url)

    def get_urls(self):
        custom = [
            path(
                "<uuid:object_id>/messages/",
                self.admin_site.admin_view(self.messages_view),
                name="messaging_conversation_messages",
            )
        ]
        return custom + super().get_urls()

    def messages_view(self, request, object_id):
        conversation = get_object_or_404(Conversation, pk=object_id)
        if (
            not request.user.is_active
            or not request.user.is_superuser
            and not getattr(request.user, "is_platform_admin", False)
        ):
            raise Http404
        if not conversation.reports.filter(status="OPEN").exists():
            raise Http404("Aucun signalement ouvert : le contenu reste privé.")
        record("conversation.messages_viewed", target=conversation, actor=request.user)
        messages = conversation.messages.select_related("sender").prefetch_related("attachments")
        context = {
            **self.admin_site.each_context(request),
            "title": "Examen d'une conversation signalée",
            "conversation": conversation,
            "messages": messages,
            "reports": conversation.reports.select_related("reporter", "reported"),
            "opts": self.model._meta,
        }
        return TemplateResponse(request, "admin/messaging/conversation/messages.html", context)


@admin.register(UserReport)
class UserReportAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("created_at", "reported", "reporter", "reason", "status")
    list_filter = ("status", "reason")
    search_fields = ("reported__phone_number", "reporter__phone_number", "details")
    readonly_fields = (
        "reporter",
        "reported",
        "conversation",
        "reason",
        "details",
        "status",
        "handled_by",
        "handled_at",
    )
    actions = ["mark_reviewed", "dismiss", "deactivate_reported_users"]

    def _close(self, request, queryset, status):
        for report in queryset.filter(status=UserReport.Status.OPEN):
            report.status, report.handled_by, report.handled_at = status, request.user, timezone.now()
            report.save(update_fields=["status", "handled_by", "handled_at"])
            record("user_report.closed", target=report, actor=request.user, status=status)

    @admin.action(description="Marquer comme traités")
    def mark_reviewed(self, request, queryset):
        self._close(request, queryset, UserReport.Status.REVIEWED)

    @admin.action(description="Classer sans suite")
    def dismiss(self, request, queryset):
        self._close(request, queryset, UserReport.Status.DISMISSED)

    @admin.action(description="Suspendre les comptes signalés (désactivation) et clore")
    def deactivate_reported_users(self, request, queryset):
        from apps.accounts.tokens import revoke_all_tokens

        for report in queryset.filter(status=UserReport.Status.OPEN).select_related("reported"):
            user = report.reported
            if not user.is_superuser:
                user.is_active = False
                user.save(update_fields=["is_active", "updated_at"])
                revoke_all_tokens(user)
                record("user.suspended_after_report", target=user, actor=request.user, report=report.pk)
        self._close(request, queryset, UserReport.Status.REVIEWED)

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(UserBlock)
class UserBlockAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("blocker", "blocked", "created_at")
    search_fields = ("blocker__phone_number", "blocked__phone_number")
