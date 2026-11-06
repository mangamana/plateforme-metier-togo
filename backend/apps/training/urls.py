from django.urls import path

from . import views

app_name = "training"


def action(name: str):
    return views.TrainingActionView.as_view(action_name=name)


def app_action(name: str):
    return views.ApplicationActionView.as_view(action_name=name)


urlpatterns = [
    # Catalogue et gestion des formations
    path("trainings/", views.TrainingListCreateView.as_view(), name="list"),
    path("trainings/categories/", views.CategoryListView.as_view(), name="categories"),
    path("trainings/mine/", views.MyTrainingsView.as_view(), name="mine"),
    path("trainings/mine/stats/", views.MyTrainingStatsView.as_view(), name="mine-stats"),
    path("trainings/<uuid:pk>/", views.TrainingDetailView.as_view(), name="detail"),
    path("trainings/<uuid:pk>/publish/", action("publish"), name="publish"),
    path("trainings/<uuid:pk>/suspend/", action("suspend"), name="suspend"),
    path("trainings/<uuid:pk>/archive/", action("archive"), name="archive"),
    path("trainings/<uuid:pk>/cancel/", action("cancel"), name="cancel"),
    path("trainings/<uuid:pk>/start/", action("start"), name="start"),
    path("trainings/<uuid:pk>/complete/", action("complete"), name="complete"),
    path("trainings/<uuid:pk>/image/", views.TrainingImageView.as_view(), name="image"),
    path("trainings/<uuid:pk>/images/<uuid:image_id>/", views.TrainingGalleryDeleteView.as_view(), name="image-delete"),
    path("trainings/<uuid:pk>/report/", views.TrainingReportView.as_view(), name="report"),
    path("trainings/<uuid:pk>/applications/", views.TrainingApplicationsView.as_view(), name="applications"),
    path("trainings/<uuid:pk>/modules/", views.TrainingModulesView.as_view(), name="modules"),
    path("trainings/<uuid:pk>/modules/reorder/", views.TrainingModulesReorderView.as_view(), name="modules-reorder"),
    path("trainings/<uuid:pk>/sessions/", views.TrainingSessionsView.as_view(), name="sessions"),
    # Candidatures
    path("training-applications/", views.MyApplicationsView.as_view(), name="my-applications"),
    path("training-applications/<uuid:pk>/", views.ApplicationDetailView.as_view(), name="application"),
    path("training-applications/<uuid:pk>/review/", app_action("review"), name="application-review"),
    path("training-applications/<uuid:pk>/accept/", app_action("accept"), name="application-accept"),
    path("training-applications/<uuid:pk>/reject/", app_action("reject"), name="application-reject"),
    path("training-applications/<uuid:pk>/waitlist/", app_action("waitlist"), name="application-waitlist"),
    path("training-applications/<uuid:pk>/cancel/", app_action("cancel"), name="application-cancel"),
    path("training-applications/<uuid:pk>/complete/", app_action("complete"), name="application-complete"),
    path(
        "training-applications/<uuid:pk>/remarks/", views.ApplicationRemarksView.as_view(), name="application-remarks"
    ),
    # Modules, progression, présences
    path("training-modules/<uuid:pk>/", views.ModuleDetailView.as_view(), name="module"),
    path("training-modules/<uuid:pk>/complete/", views.ModuleCompleteForAllView.as_view(), name="module-complete"),
    path("training-progress/", views.ProgressView.as_view(), name="progress"),
    path("training-attendance/", views.AttendanceView.as_view(), name="attendance"),
    # Compétences et attestations
    path("acquired-skills/", views.AcquiredSkillsView.as_view(), name="acquired-skills"),
    path("acquired-skills/<int:pk>/", views.AcquiredSkillDetailView.as_view(), name="acquired-skill"),
    path("training-certificates/", views.CertificatesView.as_view(), name="certificates"),
    path("training-certificates/verify/<str:code>/", views.CertificateVerifyView.as_view(), name="certificate-verify"),
    path(
        "training-certificates/<uuid:pk>/download/",
        views.CertificateDownloadView.as_view(),
        name="certificate-download",
    ),
    # Centres, invitations, formateurs
    path("training-centers/", views.CenterListView.as_view(), name="centers"),
    path("training-centers/me/", views.MyCenterView.as_view(), name="center-me"),
    path("training-centers/me/trainers/", views.CenterTrainersView.as_view(), name="center-trainers"),
    path(
        "training-centers/me/trainers/<uuid:pk>/", views.CenterTrainerDeleteView.as_view(), name="center-trainer-delete"
    ),
    path("training-centers/<slug:slug>/", views.CenterDetailView.as_view(), name="center"),
    path("training-invitations/", views.MyInvitationsView.as_view(), name="invitations"),
    path(
        "training-invitations/<uuid:pk>/accept/",
        views.InvitationResponseView.as_view(accept=True),
        name="invitation-accept",
    ),
    path(
        "training-invitations/<uuid:pk>/decline/",
        views.InvitationResponseView.as_view(accept=False),
        name="invitation-decline",
    ),
    path("trainers/<uuid:pk>/", views.TrainerPublicView.as_view(), name="trainer"),
]
