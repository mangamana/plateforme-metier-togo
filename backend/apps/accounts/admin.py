"""
Administration technique Django (réservée aux comptes is_staff).

Les rôles des utilisateurs, les demandes de rôle, les codes de vérification et le
journal de sécurité y sont en LECTURE SEULE : toute attribution ou décision passe
par les services (API, commande `assign_role`) afin d'être contrôlée et journalisée.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .forms import AdminUserChangeForm, AdminUserCreationForm
from .models import PhoneVerification, Role, RoleRequest, SecurityLog, User, UserRole


class ReadOnlyAdminMixin:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class UserRoleInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = UserRole
    fk_name = "user"
    extra = 0
    fields = ("role", "status", "granted_by", "granted_at", "revoked_by", "revoked_at", "note")
    readonly_fields = fields
    can_delete = False


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    inlines = [UserRoleInline]
    ordering = ("-date_joined",)
    list_display = ("phone_number", "first_name", "last_name", "email", "phone_verified", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff", "phone_verified", "user_roles__role")
    search_fields = ("phone_number", "first_name", "last_name", "display_name", "email")
    readonly_fields = ("date_joined", "last_login", "created_at", "updated_at", "phone_verified_at")
    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        ("Informations", {"fields": ("first_name", "last_name", "display_name", "email")}),
        ("Vérifications", {"fields": ("phone_verified", "phone_verified_at", "email_verified")}),
        ("Accès Django", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("date_joined", "last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("phone_number", "password1", "password2")}),)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "assignment_policy", "is_active", "display_order")
    list_editable = ("is_active", "display_order")
    readonly_fields = ("code", "created_at", "updated_at")

    def has_add_permission(self, request):
        # Les codes de rôle sont stables et créés par migration (commande seed_roles).
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RoleRequest)
class RoleRequestAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("user", "requested_role", "status", "auto_approved", "created_at", "reviewed_by", "reviewed_at")
    list_filter = ("status", "requested_role", "auto_approved")
    search_fields = ("user__phone_number", "user__last_name")


@admin.register(PhoneVerification)
class PhoneVerificationAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("phone_number", "purpose", "created_at", "expires_at", "attempts", "verified_at", "invalidated_at")
    list_filter = ("purpose",)
    search_fields = ("phone_number",)
    exclude = ("code_hash", "salt")


@admin.register(SecurityLog)
class SecurityLogAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "event", "user", "actor", "phone_number", "ip_address")
    list_filter = ("event",)
    search_fields = ("phone_number", "user__phone_number")
    date_hierarchy = "created_at"
