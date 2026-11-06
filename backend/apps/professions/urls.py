from django.urls import path

from . import views

app_name = "professions"

urlpatterns = [
    path("professions/categories/", views.CategoryListView.as_view(), name="categories"),
    path("professions/suggestions/", views.ProfessionSuggestionCreateView.as_view(), name="suggestions"),
    path("professions/", views.ProfessionListView.as_view(), name="list"),
    path("professions/<int:pk>/", views.ProfessionDetailView.as_view(), name="detail"),
    path("professions/<int:pk>/specialties/", views.ProfessionSpecialtyListView.as_view(), name="specialties"),
    path("skills/", views.SkillListView.as_view(), name="skills"),
]
