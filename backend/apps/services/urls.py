from django.urls import path

from . import views

app_name = "services"


def action(name: str):
    return views.RequestActionView.as_view(action_name=name)


urlpatterns = [
    path("service-requests/", views.RequestListCreateView.as_view(), name="list"),
    path("service-requests/available/", views.AvailableRequestListView.as_view(), name="available"),
    path("service-requests/<uuid:pk>/", views.RequestDetailView.as_view(), name="detail"),
    path("service-requests/<uuid:pk>/publish/", action("publish"), name="publish"),
    path("service-requests/<uuid:pk>/cancel/", action("cancel"), name="cancel"),
    path("service-requests/<uuid:pk>/start/", action("start"), name="start"),
    path("service-requests/<uuid:pk>/complete/", action("complete"), name="complete"),
    path("service-requests/<uuid:pk>/events/", views.RequestEventsView.as_view(), name="events"),
    path("service-requests/<uuid:pk>/attachments/", views.AttachmentUploadView.as_view(), name="attachments"),
    path(
        "service-requests/<uuid:pk>/attachments/<uuid:attachment_id>/",
        views.AttachmentDetailView.as_view(),
        name="attachment-detail",
    ),
    path(
        "service-requests/<uuid:pk>/attachments/<uuid:attachment_id>/download/",
        views.AttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
]
