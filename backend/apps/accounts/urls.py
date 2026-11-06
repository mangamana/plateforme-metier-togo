from django.urls import path

from . import views

app_name = "auth"

urlpatterns = [
    # Inscription, connexion, session
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("logout-all/", views.LogoutAllView.as_view(), name="logout-all"),
    # Compte courant
    path("me/", views.MeView.as_view(), name="me"),
    path("change-password/", views.ChangePasswordView.as_view(), name="change-password"),
    path("password-reset/request/", views.PasswordResetRequestView.as_view(), name="password-reset-request"),
    path("password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    # Vérification du téléphone
    path("phone/status/", views.PhoneStatusView.as_view(), name="phone-status"),
    path("phone/send-otp/", views.SendOtpView.as_view(), name="phone-send-otp"),
    path("phone/resend-otp/", views.ResendOtpView.as_view(), name="phone-resend-otp"),
    path("phone/verify-otp/", views.VerifyOtpView.as_view(), name="phone-verify-otp"),
    # Rôles
    path("roles/", views.RoleListView.as_view(), name="roles"),
    path("my-roles/", views.MyRolesView.as_view(), name="my-roles"),
    path("my-roles/<str:code>/deactivate/", views.MyRoleDeactivateView.as_view(), name="my-role-deactivate"),
    path("role-requests/", views.RoleRequestListCreateView.as_view(), name="role-requests"),
    path("role-requests/<uuid:pk>/", views.RoleRequestDetailView.as_view(), name="role-request-detail"),
    path("role-requests/<uuid:pk>/approve/", views.RoleRequestApproveView.as_view(), name="role-request-approve"),
    path("role-requests/<uuid:pk>/reject/", views.RoleRequestRejectView.as_view(), name="role-request-reject"),
    # Administration des rôles d'un utilisateur
    path("users/<uuid:user_id>/roles/", views.AdminUserRolesView.as_view(), name="admin-user-roles"),
    path(
        "users/<uuid:user_id>/roles/<str:code>/",
        views.AdminUserRoleDetailView.as_view(),
        name="admin-user-role-detail",
    ),
]
