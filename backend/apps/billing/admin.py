from django.contrib import admin

from .models import Plan, Subscription, Transaction


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "price", "duration_days", "is_active")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "ends_at", "is_test")
    readonly_fields = ("user", "plan", "starts_at", "ends_at", "is_test")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Lecture seule : une transaction n'est jamais créée ni réglée à la main."""

    list_display = ("reference", "user", "plan", "amount", "status", "provider", "is_test", "created_at")
    list_filter = ("status", "provider", "is_test")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
