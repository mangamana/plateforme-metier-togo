"""
API d'authentification et de gestion des comptes : /api/v1/auth/...

Les vues valident les entrées, appellent les services et mettent en forme les réponses.
Le refresh token ne transite que par un cookie httpOnly ; l'access token est renvoyé
dans le corps de la réponse et gardé en mémoire par le frontend.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .exceptions import InvalidRefreshToken
from .models import Role, RoleRequest, User, UserRole
from .permissions import CanManageRoleRequests, IsPlatformAdmin
from .serializers import (
    AdminRoleAssignmentSerializer,
    ChangePasswordSerializer,
    CreateRoleRequestSerializer,
    CurrentUserSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    ReviewRoleRequestSerializer,
    RoleRequestSerializer,
    RoleSerializer,
    UpdateCurrentUserSerializer,
    UserRoleSerializer,
    VerifyOtpSerializer,
)
from .services import auth as auth_service
from .services import roles as role_service
from .tokens import TokenPair, clear_refresh_cookie, issue_tokens, read_refresh_cookie, set_refresh_cookie

# En-tête exigé sur les endpoints qui lisent le cookie de session (protection CSRF :
# un site tiers ne peut pas l'ajouter sans être autorisé par la configuration CORS).
CSRF_HEADER = "HTTP_X_REQUESTED_WITH"

SessionResponse = inline_serializer(
    "SessionResponse",
    {
        "access": serializers.CharField(),
        "access_expires_in": serializers.IntegerField(),
        "user": CurrentUserSerializer(),
    },
)
OtpDispatchResponse = inline_serializer(
    "OtpDispatchResponse",
    {
        "phone_number_masked": serializers.CharField(),
        "expires_in": serializers.IntegerField(),
        "resend_available_in": serializers.IntegerField(),
        "delivery": serializers.ChoiceField(choices=["sms", "simulated"]),
        "dev_code": serializers.CharField(required=False, help_text="Développement uniquement (fournisseur simulé)."),
    },
)
DetailResponse = inline_serializer("DetailResponse", {"detail": serializers.CharField()})


def require_csrf_header(request) -> None:
    if request.META.get(CSRF_HEADER) != "XMLHttpRequest":
        raise PermissionDenied("En-tête X-Requested-With manquant.", code="csrf_header_missing")


def session_response(user: User, tokens: TokenPair, *, status_code=status.HTTP_200_OK, extra=None) -> Response:
    data = {
        "access": tokens.access,
        "access_expires_in": tokens.access_expires_in,
        "user": CurrentUserSerializer(user).data,
        **(extra or {}),
    }
    response = Response(data, status=status_code)
    set_refresh_cookie(response, tokens.refresh)
    return response


class AuthThrottleMixin:
    throttle_classes = [ScopedRateThrottle]


# --------------------------------------------------------------------------
# Inscription, connexion, session
# --------------------------------------------------------------------------
class RegisterView(AuthThrottleMixin, generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = RegisterSerializer
    throttle_scope = "auth_register"

    @extend_schema(
        summary="Créer un compte (rôle CLIENT) et envoyer le code de vérification",
        responses={
            201: inline_serializer(
                "RegisterResponse",
                {
                    "access": serializers.CharField(),
                    "access_expires_in": serializers.IntegerField(),
                    "user": CurrentUserSerializer(),
                    "otp": OtpDispatchResponse,
                },
            )
        },
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user, otp = auth_service.register_user(
            phone_number=data["phone_number"],
            password=data["password"],
            first_name=data["first_name"].strip(),
            last_name=data["last_name"].strip(),
            email=data.get("email"),
            request=request,
        )
        tokens = issue_tokens(user)
        return session_response(user, tokens, status_code=status.HTTP_201_CREATED, extra={"otp": otp})


class LoginView(AuthThrottleMixin, generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = LoginSerializer
    throttle_scope = "auth_login"

    @extend_schema(summary="Connexion par téléphone et mot de passe", responses={200: SessionResponse})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = auth_service.login(**serializer.validated_data, request=request)
        return session_response(user, tokens)


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Renouveler la session (cookie httpOnly, rotation du refresh token)",
        request=None,
        responses={200: SessionResponse},
        parameters=[
            OpenApiParameter("X-Requested-With", str, OpenApiParameter.HEADER, required=True, enum=["XMLHttpRequest"])
        ],
    )
    def post(self, request):
        require_csrf_header(request)
        try:
            user, tokens = auth_service.rotate_refresh_token(read_refresh_cookie(request), request=request)
        except InvalidRefreshToken as exc:
            response = Response(
                {"code": exc.default_code, "message": str(exc.detail)}, status=status.HTTP_401_UNAUTHORIZED
            )
            clear_refresh_cookie(response)
            return response
        return session_response(user, tokens)


class LogoutView(APIView):
    """Révoque le refresh token du cookie. Fonctionne même si l'access token a expiré."""

    permission_classes = [AllowAny]
    authentication_classes = []  # un access token expiré ne doit pas empêcher la déconnexion

    @extend_schema(summary="Déconnexion", request=None, responses={204: None})
    def post(self, request):
        require_csrf_header(request)
        auth_service.logout(read_refresh_cookie(request), request=request)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class LogoutAllView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Déconnecter tous les appareils", request=None, responses={204: None})
    def post(self, request):
        auth_service.logout_all(request.user, request=request)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


# --------------------------------------------------------------------------
# Compte courant
# --------------------------------------------------------------------------
class MeView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CurrentUserSerializer

    @extend_schema(summary="Compte de l'utilisateur connecté")
    def get(self, request):
        return Response(CurrentUserSerializer(request.user).data)

    @extend_schema(
        summary="Modifier ses informations personnelles",
        request=UpdateCurrentUserSerializer,
        responses={200: CurrentUserSerializer},
    )
    def patch(self, request):
        serializer = UpdateCurrentUserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = auth_service.update_profile(request.user, serializer.validated_data, request=request)
        return Response(CurrentUserSerializer(user).data)


class ChangePasswordView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    @extend_schema(
        summary="Changer son mot de passe (déconnecte les autres appareils)", responses={200: SessionResponse}
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = auth_service.change_password(
            request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
            request=request,
        )
        return session_response(request.user, tokens)


class PasswordResetRequestView(AuthThrottleMixin, generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PasswordResetRequestSerializer
    throttle_scope = "auth_password_reset"

    @extend_schema(
        summary="Demander un code de réinitialisation (réponse identique que le compte existe ou non)",
        responses={200: OtpDispatchResponse},
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = auth_service.request_password_reset(serializer.validated_data["phone_number"], request=request)
        return Response(
            {"detail": "Si un compte est associé à ce numéro, un code de réinitialisation a été envoyé.", **result}
        )


class PasswordResetConfirmView(AuthThrottleMixin, generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PasswordResetConfirmSerializer
    throttle_scope = "auth_password_reset"

    @extend_schema(summary="Définir un nouveau mot de passe avec le code reçu", responses={200: DetailResponse})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        auth_service.confirm_password_reset(
            phone_number=data["phone_number"], code=data["code"], new_password=data["new_password"], request=request
        )
        return Response({"detail": "Votre mot de passe a été réinitialisé. Vous pouvez vous connecter."})


# --------------------------------------------------------------------------
# Vérification du téléphone
# --------------------------------------------------------------------------
class PhoneStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="État de la vérification du téléphone",
        responses={
            200: inline_serializer(
                "PhoneStatus",
                {
                    "phone_verified": serializers.BooleanField(),
                    "phone_number_masked": serializers.CharField(),
                    "resend_available_in": serializers.IntegerField(),
                    "has_active_code": serializers.BooleanField(),
                },
            )
        },
    )
    def get(self, request):
        return Response(auth_service.phone_verification_status(request.user))


class SendOtpView(AuthThrottleMixin, APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth_otp"
    resend = False

    @extend_schema(
        summary="Envoyer un code de vérification au numéro du compte",
        request=None,
        responses={200: OtpDispatchResponse},
    )
    def post(self, request):
        return Response(auth_service.send_phone_verification(request.user, request=request, resend=self.resend))


class ResendOtpView(SendOtpView):
    resend = True

    @extend_schema(
        summary="Renvoyer un code (après le délai d'attente)", request=None, responses={200: OtpDispatchResponse}
    )
    def post(self, request):
        return super().post(request)


class VerifyOtpView(AuthThrottleMixin, generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VerifyOtpSerializer
    throttle_scope = "auth_otp"

    @extend_schema(summary="Valider le code reçu par SMS", responses={200: CurrentUserSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = auth_service.verify_phone(request.user, serializer.validated_data["code"], request=request)
        return Response(CurrentUserSerializer(user).data)


# --------------------------------------------------------------------------
# Rôles
# --------------------------------------------------------------------------
class RoleListView(generics.ListAPIView):
    """Référentiel public des rôles actifs et de leur mode d'attribution."""

    permission_classes = [AllowAny]
    serializer_class = RoleSerializer
    pagination_class = None
    queryset = Role.objects.filter(is_active=True)


class MyRolesView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserRoleSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # génération du schéma OpenAPI
            return UserRole.objects.none()
        return (
            UserRole.objects.filter(user=self.request.user, status=UserRole.Status.ACTIVE, role__is_active=True)
            .select_related("role")
            .order_by("role__display_order")
        )


class MyRoleDeactivateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Désactiver un de ses rôles en activation libre", request=None, responses={204: None})
    def post(self, request, code):
        role_service.deactivate_own_role(request.user, code, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoleRequestListCreateView(AuthThrottleMixin, generics.ListCreateAPIView):
    """
    GET  : mes demandes ; `?scope=all` (administrateurs) : toutes les demandes, `?status=PENDING` pour filtrer.
    POST : demander un rôle (approuvé automatiquement s'il est en activation libre).
    """

    permission_classes = [IsAuthenticated]
    serializer_class = RoleRequestSerializer
    throttle_scope = "auth_role_request"

    def get_throttles(self):
        # La limite ne s'applique qu'aux créations de demandes.
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(
        parameters=[
            OpenApiParameter("scope", str, enum=["mine", "all"]),
            OpenApiParameter("status", str, enum=[s.value for s in RoleRequest.Status]),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        queryset = RoleRequest.objects.select_related("user", "requested_role")
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        if self.request.query_params.get("scope") == "all":
            if not self.request.user.is_platform_admin:
                raise PermissionDenied("Seuls les administrateurs peuvent consulter toutes les demandes.")
        else:
            queryset = queryset.filter(user=self.request.user)
        status_filter = self.request.query_params.get("status")
        if status_filter in RoleRequest.Status.values:
            queryset = queryset.filter(status=status_filter)
        return queryset.order_by("-created_at")

    @extend_schema(request=CreateRoleRequestSerializer, responses={201: RoleRequestSerializer})
    def post(self, request, *args, **kwargs):
        serializer = CreateRoleRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role_request = role_service.create_role_request(
            request.user, serializer.validated_data["role"], serializer.validated_data["reason"], request=request
        )
        return Response(RoleRequestSerializer(role_request).data, status=status.HTTP_201_CREATED)


class RoleRequestDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = RoleRequestSerializer

    def get_queryset(self):
        queryset = RoleRequest.objects.select_related("user", "requested_role")
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        # Une demande d'autrui renvoie 404 (pas de fuite d'existence), sauf pour un administrateur.
        return queryset if self.request.user.is_platform_admin else queryset.filter(user=self.request.user)


class RoleRequestApproveView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated, CanManageRoleRequests]
    serializer_class = ReviewRoleRequestSerializer

    @extend_schema(summary="Approuver une demande de rôle", responses={200: RoleRequestSerializer})
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role_request = role_service.approve_role_request(
            pk, request.user, serializer.validated_data["review_note"], request=request
        )
        return Response(RoleRequestSerializer(role_request).data)


class RoleRequestRejectView(RoleRequestApproveView):
    @extend_schema(summary="Refuser une demande de rôle (motif obligatoire)", responses={200: RoleRequestSerializer})
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role_request = role_service.reject_role_request(
            pk, request.user, serializer.validated_data["review_note"], request=request
        )
        return Response(RoleRequestSerializer(role_request).data)


class AdminUserRolesView(generics.GenericAPIView):
    """Attribution d'un rôle par un administrateur (ADMIN : super-utilisateur uniquement)."""

    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    serializer_class = AdminRoleAssignmentSerializer
    queryset = User.objects.none()  # documentation OpenAPI ; l'utilisateur est chargé explicitement

    @extend_schema(summary="Rôles actifs d'un utilisateur", responses={200: UserRoleSerializer(many=True)})
    def get(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        user_roles = target.user_roles.filter(status=UserRole.Status.ACTIVE).select_related("role")
        return Response(UserRoleSerializer(user_roles, many=True).data)

    @extend_schema(summary="Attribuer un rôle à un utilisateur", responses={201: UserRoleSerializer})
    def post(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_role = role_service.admin_assign_role(
            target,
            serializer.validated_data["role"],
            request.user,
            serializer.validated_data["note"],
            request=request,
        )
        return Response(UserRoleSerializer(user_role).data, status=status.HTTP_201_CREATED)


class AdminUserRoleDetailView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(summary="Retirer un rôle à un utilisateur", responses={204: None})
    def delete(self, request, user_id, code):
        target = get_object_or_404(User, pk=user_id)
        role_service.admin_revoke_role(target, code, request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)
