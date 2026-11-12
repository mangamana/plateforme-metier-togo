from django.urls import path

from . import views

app_name = "domestic"

urlpatterns = [
    path("domestic/services/", views.ServiceCatalogView.as_view(), name="services"),
    path("domestic/offers/", views.OfferListView.as_view(), name="offers"),
    path("domestic/offers/mine/", views.MyOfferView.as_view(), name="mine"),
    path("domestic/offers/mine/publish/", views.MyOfferActionView.as_view(action_name="publish"), name="publish"),
    path("domestic/offers/mine/pause/", views.MyOfferActionView.as_view(action_name="pause"), name="pause"),
    path("domestic/offers/<uuid:pk>/", views.OfferDetailView.as_view(), name="offer"),
]
