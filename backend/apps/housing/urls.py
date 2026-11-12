from django.urls import path

from . import views

app_name = "housing"

urlpatterns = [
    path("housing/properties/", views.PropertyListCreateView.as_view(), name="properties"),
    path("housing/mine/", views.MyPropertiesView.as_view(), name="mine"),
    path("housing/properties/<uuid:pk>/", views.PropertyDetailView.as_view(), name="property"),
    path(
        "housing/properties/<uuid:pk>/publish/", views.PropertyActionView.as_view(action_name="publish"), name="publish"
    ),
    path("housing/properties/<uuid:pk>/close/", views.PropertyActionView.as_view(action_name="close"), name="close"),
    path("housing/properties/<uuid:pk>/photos/", views.PhotoUploadView.as_view(), name="photos"),
    path("housing/properties/<uuid:pk>/photos/<uuid:photo_id>/", views.PhotoDeleteView.as_view(), name="photo"),
    path("housing/properties/<uuid:pk>/visits/", views.VisitCreateView.as_view(), name="visit-create"),
    path("housing/properties/<uuid:pk>/contact/", views.ContactView.as_view(), name="contact"),
    path("housing/visits/", views.VisitListView.as_view(), name="visits"),
    path(
        "housing/visits/<uuid:pk>/accept/",
        views.VisitActionView.as_view(action_name="accept_visit"),
        name="visit-accept",
    ),
    path(
        "housing/visits/<uuid:pk>/decline/",
        views.VisitActionView.as_view(action_name="decline_visit"),
        name="visit-decline",
    ),
    path(
        "housing/visits/<uuid:pk>/cancel/",
        views.VisitActionView.as_view(action_name="cancel_visit"),
        name="visit-cancel",
    ),
]
