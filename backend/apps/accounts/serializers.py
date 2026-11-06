"""
Sérialisation et validation des entrées de l'API des comptes.

Aucun serializer n'expose le mot de passe, un code OTP ou un jeton.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.languages import LANGUAGES

from .models import Role, RoleRequest, User, UserRole
from .validators import normalize_phone_number, validate_e164

PASSWORD_MAX_LENGTH = 128


class PhoneNumberField(serializers.CharField):
    """Accepte « 90 12 34 56 », « 0022890123456 » ou « +22890123456 » ; renvoie l'E.164."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 20)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        value = normalize_phone_number(super().to_internal_value(data))
        try:
            validate_e164(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value


def password_field(**kwargs):
    return serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=PASSWORD_MAX_LENGTH,
        style={"input_type": "password"},
        **kwargs,
    )


class OtpCodeField(serializers.RegexField):
    def __init__(self, **kwargs):
        super().__init__(r"^\d{6}$", error_messages={"invalid": "Le code doit comporter 6 chiffres."}, **kwargs)


# --------------------------------------------------------------------------
# Rôles
# --------------------------------------------------------------------------
class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["code", "name", "description", "assignment_policy"]


class UserRoleSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="role.code")
    name = serializers.CharField(source="role.name")
    assignment_policy = serializers.CharField(source="role.assignment_policy")

    class Meta:
        model = UserRole
        fields = ["code", "name", "assignment_policy", "granted_at"]


# --------------------------------------------------------------------------
# Utilisateur courant
# --------------------------------------------------------------------------
class CurrentUserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    is_platform_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "display_name",
            "phone_number",
            "email",
            "phone_verified",
            "email_verified",
            "preferred_language",
            "roles",
            "is_platform_admin",
            "date_joined",
        ]
        read_only_fields = fields

    def get_roles(self, user) -> list[dict]:
        user_roles = (
            user.user_roles.filter(status=UserRole.Status.ACTIVE, role__is_active=True)
            .select_related("role")
            .order_by("role__display_order")
        )
        return UserRoleSerializer(user_roles, many=True).data


class UpdateCurrentUserSerializer(serializers.ModelSerializer):
    """Seuls les champs personnels sont modifiables ici (ni rôles, ni téléphone, ni droits)."""

    first_name = serializers.CharField(max_length=80, required=False)
    last_name = serializers.CharField(max_length=80, required=False)
    display_name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_null=True, allow_blank=True)
    preferred_language = serializers.ChoiceField(choices=[c for c, _ in LANGUAGES], required=False)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "display_name", "email", "preferred_language"]

    def validate_email(self, value):
        if not value:
            return None
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return value


# --------------------------------------------------------------------------
# Inscription / connexion / mots de passe
# --------------------------------------------------------------------------
class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    phone_number = PhoneNumberField()
    email = serializers.EmailField(required=False, allow_null=True, allow_blank=True)
    password = password_field()
    password_confirmation = password_field()
    accept_terms = serializers.BooleanField()

    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError(
                "Un compte existe déjà avec ce numéro. Connectez-vous ou utilisez « Mot de passe oublié »."
            )
        return value

    def validate_email(self, value):
        if not value:
            return None
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return value

    def validate_accept_terms(self, value):
        if value is not True:
            raise serializers.ValidationError("Vous devez accepter les conditions d'utilisation.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirmation"]:
            raise serializers.ValidationError({"password_confirmation": ["Les mots de passe ne correspondent pas."]})
        return attrs


class LoginSerializer(serializers.Serializer):
    phone_number = PhoneNumberField()
    password = password_field()


class ChangePasswordSerializer(serializers.Serializer):
    current_password = password_field()
    new_password = password_field()
    new_password_confirmation = password_field()

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirmation"]:
            raise serializers.ValidationError(
                {"new_password_confirmation": ["Les mots de passe ne correspondent pas."]}
            )
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    phone_number = PhoneNumberField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    phone_number = PhoneNumberField()
    code = OtpCodeField()
    new_password = password_field()
    new_password_confirmation = password_field()

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirmation"]:
            raise serializers.ValidationError(
                {"new_password_confirmation": ["Les mots de passe ne correspondent pas."]}
            )
        return attrs


class VerifyOtpSerializer(serializers.Serializer):
    code = OtpCodeField()


# --------------------------------------------------------------------------
# Demandes de rôle
# --------------------------------------------------------------------------
class RoleRequestSerializer(serializers.ModelSerializer):
    requested_role = RoleSerializer(read_only=True)
    user = serializers.SerializerMethodField()

    class Meta:
        model = RoleRequest
        fields = [
            "id",
            "user",
            "requested_role",
            "status",
            "reason",
            "review_note",
            "auto_approved",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_user(self, obj) -> dict:
        # Informations minimales du demandeur, visibles par lui-même et les administrateurs uniquement.
        return {
            "id": str(obj.user_id),
            "first_name": obj.user.first_name,
            "last_name": obj.user.last_name,
            "phone_number": obj.user.phone_number,
            "phone_verified": obj.user.phone_verified,
        }


class CreateRoleRequestSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=32)
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class ReviewRoleRequestSerializer(serializers.Serializer):
    review_note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class AdminRoleAssignmentSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=32)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
