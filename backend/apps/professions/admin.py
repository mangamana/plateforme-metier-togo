from django.contrib import admin, messages
from rest_framework.exceptions import ValidationError

from .models import Profession, ProfessionCategory, ProfessionSpecialty, ProfessionSuggestion, Skill
from .services import accept_suggestion, reject_suggestion


class ActivationActionsMixin:
    actions = ["deactivate", "activate"]

    @admin.action(description="Désactiver la sélection (plutôt que supprimer)")
    def deactivate(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Réactiver la sélection")
    def activate(self, request, queryset):
        queryset.update(is_active=True)


class ProfessionInline(admin.TabularInline):
    model = Profession
    fields = ("name", "is_active", "display_order")
    extra = 0
    show_change_link = True


@admin.register(ProfessionCategory)
class ProfessionCategoryAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ("name", "icon", "is_active", "display_order")
    list_editable = ("is_active", "display_order")
    search_fields = ("name",)
    inlines = [ProfessionInline]


class SpecialtyInline(admin.TabularInline):
    model = ProfessionSpecialty
    fields = ("name", "is_active", "display_order")
    extra = 1


@admin.register(Profession)
class ProfessionAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ("name", "category", "is_active", "display_order")
    list_filter = ("category", "is_active")
    list_editable = ("is_active",)
    search_fields = ("name", "synonyms")
    inlines = [SpecialtyInline]


@admin.register(ProfessionSpecialty)
class ProfessionSpecialtyAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ("name", "profession", "is_active")
    list_filter = ("is_active", "profession__category")
    search_fields = ("name", "profession__name")
    autocomplete_fields = ("profession",)


@admin.register(Skill)
class SkillAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ("name", "status", "is_active", "created_by", "created_at")
    list_filter = ("status", "is_active", "professions__category")
    search_fields = ("name", "normalized_name")
    filter_horizontal = ("professions",)
    readonly_fields = ("normalized_name", "created_by", "created_at")
    actions = ["validate_skills", "deactivate", "activate"]

    @admin.action(description="Valider les compétences proposées")
    def validate_skills(self, request, queryset):
        count = queryset.update(status=Skill.Status.VALIDATED)
        self.message_user(request, f"{count} compétence(s) validée(s).")


@admin.register(ProfessionSuggestion)
class ProfessionSuggestionAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "user", "status", "created_at")
    list_filter = ("status", "category")
    search_fields = ("name", "user__phone_number")
    readonly_fields = ("user", "name", "description", "created_at", "reviewed_by", "reviewed_at", "created_profession")
    fields = (
        "name",
        "category",
        "description",
        "user",
        "status",
        "review_note",
        "reviewed_by",
        "reviewed_at",
        "created_profession",
        "created_at",
    )
    actions = ["accept", "reject"]

    @admin.action(description="Accepter : créer le métier dans la catégorie choisie")
    def accept(self, request, queryset):
        for suggestion in queryset.filter(status=ProfessionSuggestion.Status.PENDING):
            try:
                accept_suggestion(suggestion, request.user)
            except ValidationError as exc:
                self.message_user(request, f"« {suggestion.name} » : {exc.detail[0]}", level=messages.ERROR)

    @admin.action(description="Refuser les suggestions sélectionnées")
    def reject(self, request, queryset):
        for suggestion in queryset.filter(status=ProfessionSuggestion.Status.PENDING):
            reject_suggestion(suggestion, request.user)
