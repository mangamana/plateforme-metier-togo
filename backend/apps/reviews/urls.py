from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("reviews/", views.ReviewListCreateView.as_view(), name="list"),
    path("reviews/<uuid:pk>/", views.ReviewDetailView.as_view(), name="detail"),
    path("reviews/<uuid:pk>/reply/", views.ReviewReplyView.as_view(), name="reply"),
    path("reviews/<uuid:pk>/report/", views.ReviewReportView.as_view(), name="report"),
    path("profiles/<slug:slug>/reviews/", views.PublicProfileReviewsView.as_view(), name="profile-reviews"),
]
