from django.urls import path

from . import views

app_name = "marketplace"

urlpatterns = [
    path("marketplace/listings/", views.ListingListCreateView.as_view(), name="listings"),
    path("marketplace/mine/", views.MyListingsView.as_view(), name="mine"),
    path("marketplace/listings/<uuid:pk>/", views.ListingDetailView.as_view(), name="listing"),
    path(
        "marketplace/listings/<uuid:pk>/publish/",
        views.ListingActionView.as_view(action_name="publish"),
        name="publish",
    ),
    path("marketplace/listings/<uuid:pk>/close/", views.ListingActionView.as_view(action_name="close"), name="close"),
    path("marketplace/listings/<uuid:pk>/cover/", views.ListingCoverView.as_view(), name="cover"),
    path("marketplace/listings/<uuid:pk>/availability/", views.AvailabilityView.as_view(), name="availability"),
    path("marketplace/listings/<uuid:pk>/reservations/", views.ListingReserveView.as_view(), name="reserve"),
    path("marketplace/listings/<uuid:pk>/contact/", views.ListingContactView.as_view(), name="contact"),
    path("marketplace/reservations/", views.ReservationListView.as_view(), name="reservations"),
    path(
        "marketplace/reservations/<uuid:pk>/accept/",
        views.ReservationActionView.as_view(action_name="accept"),
        name="reservation-accept",
    ),
    path(
        "marketplace/reservations/<uuid:pk>/decline/",
        views.ReservationActionView.as_view(action_name="decline"),
        name="reservation-decline",
    ),
    path(
        "marketplace/reservations/<uuid:pk>/cancel/",
        views.ReservationActionView.as_view(action_name="cancel"),
        name="reservation-cancel",
    ),
]
