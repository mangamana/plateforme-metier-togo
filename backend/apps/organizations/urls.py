from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("organizations/", views.OrganizationCreateView.as_view(), name="create"),
    path("organizations/me/", views.MyOrganizationView.as_view(), name="me"),
    path("organizations/me/images/", views.OrganizationImageView.as_view(), name="images"),
]
