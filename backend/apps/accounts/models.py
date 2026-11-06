import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.core.models import UUIDPrimaryKeyModel

from .managers import UserManager
from .roles import AssignmentPolicy, RoleCode
from .validators import validate_e164


class User(UUIDPrimaryKeyModel, AbstractBaseUser, PermissionsMixin):
    """
    Compte utilisateur identifié par son numéro de téléphone (e-mail facultatif).

    Les rôles métier sont portés par UserRole (un compte peut en cumuler plusieurs).
    `is_staff` / `is_superuser` ne concernent que l'interface d'administration Django.
    """

    phone_number = models.CharField(
        "numéro de téléphone",
        max_length=16,
        unique=True,
        validators=[validate_e164],
        help_text="Format international E.164, par exemple +22890123456.",
    )
    # NULL (et non "") pour que l'unicité ne s'applique qu'aux e-mails renseignés.
    email = models.EmailField("adresse e-mail", blank=True, null=True)  # noqa: DJ001
    first_name = models.CharField("prénom", max_length=80, blank=True)
    last_name = models.CharField("nom", max_length=80, blank=True)
    display_name = models.CharField("nom d'affichage", max_length=80, blank=True)
    phone_verified = models.BooleanField("téléphone vérifié", default=False)
    preferred_language = models.CharField("langue préférée", max_length=3, default="fr")
    phone_verified_at = models.DateTimeField("téléphone vérifié le", null=True, blank=True)
    email_verified = models.BooleanField("e-mail vérifié", default=False)
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès à l'administration Django", default=False)
    date_joined = models.DateTimeField("date d'inscription", default=timezone.now)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)
    # Incrémenté pour invalider immédiatement tous les jetons émis (mot de passe changé,
    # déconnexion de tous les appareils, suspension). Voir authentication.py.
    token_version = models.PositiveIntegerField(default=0, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(email__isnull=False),
                name="accounts_user_unique_email_ci",
            ),
        ]

    def __str__(self) -> str:
        return self.get_full_name() or self.display_name or self.phone_number

    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name or self.display_name or self.phone_number

    @property
    def active_role_codes(self) -> set[str]:
        """Codes des rôles actifs (rôles actifs dans le référentiel uniquement)."""
        if not hasattr(self, "_active_role_codes"):
            self._active_role_codes = set(
                self.user_roles.filter(status=UserRole.Status.ACTIVE, role__is_active=True).values_list(
                    "role__code", flat=True
                )
            )
        return self._active_role_codes

    def has_role(self, *codes: str) -> bool:
        return bool(self.active_role_codes & set(codes))

    @property
    def is_platform_admin(self) -> bool:
        return self.is_active and (self.is_superuser or self.has_role(RoleCode.ADMIN))

    def clear_role_cache(self) -> None:
        self.__dict__.pop("_active_role_codes", None)


class Role(models.Model):
    """Rôle de la plateforme (référentiel administrable, codes stables)."""

    code = models.CharField("code", max_length=32, unique=True, choices=RoleCode.choices)
    name = models.CharField("libellé", max_length=80)
    description = models.TextField("description", blank=True)
    assignment_policy = models.CharField(
        "mode d'attribution", max_length=20, choices=AssignmentPolicy.choices, default=AssignmentPolicy.ADMIN_ONLY
    )
    is_active = models.BooleanField("actif", default=True)
    display_order = models.PositiveSmallIntegerField("ordre d'affichage", default=100)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "rôle"
        verbose_name_plural = "rôles"
        ordering = ["display_order", "code"]

    def __str__(self) -> str:
        return self.name


class UserRole(models.Model):
    """Association utilisateur ↔ rôle, avec son historique d'attribution et de retrait."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Actif"
        REVOKED = "REVOKED", "Retiré"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.ACTIVE)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="attribué par",
        help_text="Vide lorsque le rôle a été activé par l'utilisateur lui-même ou par le système.",
    )
    granted_at = models.DateTimeField("attribué le", default=timezone.now)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    revoked_at = models.DateTimeField("retiré le", null=True, blank=True)
    note = models.CharField("motif", max_length=255, blank=True)

    class Meta:
        verbose_name = "rôle d'un utilisateur"
        verbose_name_plural = "rôles des utilisateurs"
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="accounts_userrole_unique")]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self) -> str:
        return f"{self.user} — {self.role.code} ({self.status})"


class RoleRequest(models.Model):
    """Demande d'activation d'un rôle par un utilisateur."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        APPROVED = "APPROVED", "Approuvée"
        REJECTED = "REJECTED", "Refusée"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="role_requests")
    requested_role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="requests")
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING)
    reason = models.TextField("motivation", blank=True, max_length=1000)
    review_note = models.TextField("motif de la décision", blank=True, max_length=1000)
    auto_approved = models.BooleanField("approuvée automatiquement", default=False)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField("examinée le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "demande de rôle"
        verbose_name_plural = "demandes de rôle"
        ordering = ["-created_at"]
        constraints = [
            # Une seule demande en attente par utilisateur et par rôle.
            models.UniqueConstraint(
                fields=["user", "requested_role"],
                condition=Q(status="PENDING"),
                name="accounts_rolerequest_unique_pending",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return f"{self.user} → {self.requested_role.code} ({self.status})"


class PhoneVerification(models.Model):
    """
    Code à usage unique envoyé par SMS.

    Le code n'est jamais stocké en clair : seule une empreinte HMAC salée l'est.
    """

    class Purpose(models.TextChoices):
        PHONE_VERIFICATION = "PHONE_VERIFICATION", "Vérification du téléphone"
        PASSWORD_RESET = "PASSWORD_RESET", "Réinitialisation du mot de passe"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="phone_verifications", null=True, blank=True
    )
    phone_number = models.CharField("numéro", max_length=16)
    purpose = models.CharField("usage", max_length=20, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64, editable=False)
    salt = models.CharField(max_length=32, editable=False)
    expires_at = models.DateTimeField("expire le")
    attempts = models.PositiveSmallIntegerField("tentatives", default=0)
    max_attempts = models.PositiveSmallIntegerField("tentatives autorisées")
    verified_at = models.DateTimeField("utilisé le", null=True, blank=True)
    invalidated_at = models.DateTimeField("invalidé le", null=True, blank=True)
    delivery_provider = models.CharField("fournisseur SMS", max_length=30, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "code de vérification"
        verbose_name_plural = "codes de vérification"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["phone_number", "purpose", "created_at"])]

    def __str__(self) -> str:
        return f"{self.get_purpose_display()} — {self.phone_number[:4]}…"

    @property
    def is_usable(self) -> bool:
        return (
            self.verified_at is None
            and self.invalidated_at is None
            and self.attempts < self.max_attempts
            and self.expires_at > timezone.now()
        )


class SecurityLog(models.Model):
    """
    Journal des événements de sécurité (ajout seul).

    Ne contient jamais de mot de passe, de code OTP ni de jeton.
    """

    class Event(models.TextChoices):
        REGISTERED = "REGISTERED", "Inscription"
        LOGIN_SUCCEEDED = "LOGIN_SUCCEEDED", "Connexion réussie"
        LOGIN_FAILED = "LOGIN_FAILED", "Échec de connexion"
        LOGIN_LOCKED = "LOGIN_LOCKED", "Connexion bloquée (trop d'échecs)"
        LOGOUT = "LOGOUT", "Déconnexion"
        LOGOUT_ALL = "LOGOUT_ALL", "Déconnexion de tous les appareils"
        TOKEN_REFRESH_REJECTED = "TOKEN_REFRESH_REJECTED", "Renouvellement de session refusé"
        PROFILE_UPDATED = "PROFILE_UPDATED", "Informations personnelles modifiées"
        PASSWORD_CHANGED = "PASSWORD_CHANGED", "Mot de passe modifié"
        PASSWORD_RESET_REQUESTED = "PASSWORD_RESET_REQUESTED", "Réinitialisation du mot de passe demandée"
        PASSWORD_RESET_COMPLETED = "PASSWORD_RESET_COMPLETED", "Mot de passe réinitialisé"
        OTP_SENT = "OTP_SENT", "Code de vérification envoyé"
        OTP_FAILED = "OTP_FAILED", "Code de vérification erroné"
        PHONE_VERIFIED = "PHONE_VERIFIED", "Téléphone vérifié"
        ROLE_GRANTED = "ROLE_GRANTED", "Rôle attribué"
        ROLE_REVOKED = "ROLE_REVOKED", "Rôle retiré"
        ROLE_REQUESTED = "ROLE_REQUESTED", "Rôle demandé"
        ROLE_REQUEST_APPROVED = "ROLE_REQUEST_APPROVED", "Demande de rôle approuvée"
        ROLE_REQUEST_REJECTED = "ROLE_REQUEST_REJECTED", "Demande de rôle refusée"
        ROLE_REQUEST_DENIED = "ROLE_REQUEST_DENIED", "Demande de rôle non autorisée"
        ACCESS_DENIED = "ACCESS_DENIED", "Tentative d'accès non autorisée"

    id = models.BigAutoField(primary_key=True)
    event = models.CharField("événement", max_length=32, choices=Event.choices)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="security_logs"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Auteur de l'action lorsqu'il diffère de l'utilisateur concerné (administrateur).",
    )
    phone_number = models.CharField("numéro concerné", max_length=16, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    details = models.JSONField("détails", default=dict, blank=True)
    created_at = models.DateTimeField("date", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "événement de sécurité"
        verbose_name_plural = "journal de sécurité"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event", "created_at"]),
            models.Index(fields=["phone_number", "event", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.get_event_display()}"
