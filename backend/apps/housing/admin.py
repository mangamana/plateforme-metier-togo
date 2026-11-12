from django.contrib import admin

from .models import Property, PropertyPhoto, VisitRequest


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("title", "offer", "property_type", "price", "status", "owner", "created_at")
    list_filter = ("offer", "property_type", "status")
    search_fields = ("title",)


admin.site.register(PropertyPhoto)


@admin.register(VisitRequest)
class VisitRequestAdmin(admin.ModelAdmin):
    list_display = ("property", "visitor", "scheduled_at", "status")
    list_filter = ("status",)
