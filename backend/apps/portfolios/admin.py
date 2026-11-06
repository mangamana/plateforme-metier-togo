from django.contrib import admin

from .models import PortfolioItem, PortfolioMedia


class MediaInline(admin.TabularInline):
    model = PortfolioMedia
    fields = ("media_type", "file", "original_name", "size_bytes")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(PortfolioItem)
class PortfolioItemAdmin(admin.ModelAdmin):
    list_display = ("title", "profile", "visibility_status", "is_featured", "created_at")
    list_filter = ("visibility_status", "is_featured", "category")
    search_fields = ("title", "profile__slug")
    readonly_fields = ("profile", "cover", "created_at", "updated_at")
    inlines = [MediaInline]
    actions = ["make_private"]

    @admin.action(description="Rendre privées (retrait de la page publique)")
    def make_private(self, request, queryset):
        queryset.update(visibility_status=PortfolioItem.Visibility.PRIVATE)
