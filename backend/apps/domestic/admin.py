from django.contrib import admin

from .models import DomesticOffer


@admin.register(DomesticOffer)
class DomesticOfferAdmin(admin.ModelAdmin):
    list_display = ("display_name", "provider_type", "availability", "status", "created_at")
    list_filter = ("provider_type", "availability", "status")
    search_fields = ("display_name",)
    exclude = ("contact_phone",)  # le numéro n'est pas affiché dans l'interface technique
