from django.urls import path

from . import views

app_name = "assistant"

urlpatterns = [
    path("ai/status/", views.StatusView.as_view(), name="status"),
    path("ai/search/", views.SearchView.as_view(), name="search"),
    path("ai/recommendations/", views.RecommendationsView.as_view(), name="recommendations"),
    path("ai/assistant/", views.AssistantView.as_view(), name="assistant"),
    path("ai/writing-help/", views.WritingHelpView.as_view(), name="writing-help"),
    path("ai/transcribe/", views.TranscribeView.as_view(), name="transcribe"),
]
