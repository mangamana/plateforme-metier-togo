from django.urls import path

from . import views

app_name = "locations"

urlpatterns = [
    path("regions/", views.RegionListView.as_view(), name="regions"),
    path("prefectures/", views.PrefectureListView.as_view(), name="prefectures"),
    path("communes/", views.CommuneListView.as_view(), name="communes"),
    path("search/", views.LocationSearchView.as_view(), name="search"),
    path("<int:pk>/", views.LocationDetailView.as_view(), name="detail"),
    path("<int:pk>/children/", views.ChildrenListView.as_view(), name="children"),
]
