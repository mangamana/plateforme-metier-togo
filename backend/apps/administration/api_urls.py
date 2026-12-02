from django.urls import include, path

from . import api

app_name = "administration"


def verification_action(name: str):
    return api.VerificationActionView.as_view(action_name=name)


admin_patterns = [
    path("dashboard/", api.DashboardView.as_view(), name="dashboard"),
    path("users/", api.UserListView.as_view(), name="users"),
    path("users/<uuid:pk>/", api.UserDetailView.as_view(), name="user"),
    path("users/<uuid:pk>/suspend/", api.UserSuspendView.as_view(), name="user-suspend"),
    path("users/<uuid:pk>/reactivate/", api.UserSuspendView.as_view(reactivate=True), name="user-reactivate"),
    path("users/<uuid:pk>/roles/", api.UserRoleChangeView.as_view(), name="user-role-assign"),
    path("users/<uuid:pk>/roles/revoke/", api.UserRoleChangeView.as_view(revoke=True), name="user-role-revoke"),
    path("roles/", api.RoleListView.as_view(), name="roles"),
    path("roles/<str:code>/users/", api.RoleUsersView.as_view(), name="role-users"),
    path("verifications/", api.VerificationListView.as_view(), name="verifications"),
    path("verifications/<uuid:pk>/", api.VerificationDetailView.as_view(), name="verification"),
    path("verifications/<uuid:pk>/start_review/", verification_action("start_review"), name="verification-start"),
    path("verifications/<uuid:pk>/request_info/", verification_action("request_info"), name="verification-info"),
    path("verifications/<uuid:pk>/validate/", verification_action("validate"), name="verification-validate"),
    path("verifications/<uuid:pk>/reject/", verification_action("reject"), name="verification-reject"),
    path("verifications/<uuid:pk>/suspend/", verification_action("suspend"), name="verification-suspend"),
    path(
        "verifications/<uuid:pk>/documents/<uuid:doc_id>/",
        api.VerificationDocumentView.as_view(),
        name="verification-document",
    ),
    path("organizations/", api.OrganizationListView.as_view(), name="organizations"),
    path(
        "organizations/<uuid:pk>/verification/",
        api.OrganizationVerificationView.as_view(),
        name="organization-verification",
    ),
    path("moderation/", api.ModerationQueueView.as_view(), name="moderation"),
    path("moderation/<str:type>/<str:pk>/history/", api.ModerationHistoryView.as_view(), name="moderation-history"),
    path("moderation/<str:type>/<str:pk>/<str:action>/", api.ModerationActionView.as_view(), name="moderation-action"),
    path("reports/", api.ReportListView.as_view(), name="reports"),
    path("reports/<str:source>/<str:pk>/handle/", api.ReportHandleView.as_view(), name="report-handle"),
    path("audit-logs/", api.AuditLogListView.as_view(), name="audit-logs"),
    path("categories/<str:model>/", api.CategoryListView.as_view(), name="categories"),
    path("categories/<str:model>/<int:pk>/", api.CategoryDetailView.as_view(), name="category"),
    path("settings/", api.SettingsView.as_view(), name="settings"),
    path("trainings/", api.ContentListView.as_view(kind="trainings"), name="trainings"),
    path("trainings/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="trainings"), name="training-action"),
    path("jobs/", api.ContentListView.as_view(kind="jobs"), name="jobs"),
    path("jobs/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="jobs"), name="job-action"),
    path("missions/", api.ContentListView.as_view(kind="missions"), name="missions"),
    path("marketplace/", api.ContentListView.as_view(kind="marketplace"), name="marketplace"),
    path(
        "marketplace/<uuid:pk>/<str:action>/",
        api.ContentActionView.as_view(kind="marketplace"),
        name="marketplace-action",
    ),
    path("housing/", api.ContentListView.as_view(kind="housing"), name="housing"),
    path("housing/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="housing"), name="housing-action"),
    path("domestic/", api.ContentListView.as_view(kind="domestic"), name="domestic"),
    path("domestic/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="domestic"), name="domestic-action"),
    path("posts/", api.ContentListView.as_view(kind="posts"), name="posts"),
    path("posts/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="posts"), name="posts-action"),
    path("plans/", api.PlanListView.as_view(), name="plans"),
    path("plans/<int:pk>/", api.PlanDetailView.as_view(), name="plan"),
    path("transactions/", api.TransactionAdminListView.as_view(), name="transactions"),
    path("missions/<uuid:pk>/<str:action>/", api.ContentActionView.as_view(kind="missions"), name="mission-action"),
    path("exports/<str:name>/", api.ExportView.as_view(), name="export"),
]

urlpatterns = [
    path("admin/", include(admin_patterns)),
    path("public-settings/", api.PublicSettingsView.as_view(), name="public-settings"),
    path("verifications/", api.MyVerificationsView.as_view(), name="my-verifications"),
    path("verifications/<uuid:pk>/", api.MyVerificationDetailView.as_view(), name="my-verification"),
    path(
        "verifications/<uuid:pk>/documents/",
        api.MyVerificationDocumentsView.as_view(),
        name="my-verification-documents",
    ),
    path(
        "verifications/<uuid:pk>/documents/<uuid:doc_id>/",
        api.MyVerificationDocumentView.as_view(),
        name="my-verification-document",
    ),
    path("verifications/<uuid:pk>/respond/", api.MyVerificationRespondView.as_view(), name="my-verification-respond"),
    path("reports/", api.ReportCreateView.as_view(), name="reports-create"),
]
