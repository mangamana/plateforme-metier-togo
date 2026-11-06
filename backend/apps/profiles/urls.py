from django.urls import path

from apps.portfolios import views as portfolio

from . import views

app_name = "profiles"

urlpatterns = [
    path("languages/", views.LanguageListView.as_view(), name="languages"),
    path("trainer-profiles/me/", views.TrainerProfileView.as_view(), name="trainer-me"),
    path("profiles/", views.ProfileCreateView.as_view(), name="create"),
    # Mon profil (les routes « me » sont déclarées avant la route publique par slug)
    path("profiles/me/", views.MyProfileView.as_view(), name="me"),
    path("profiles/me/publish/", views.PublishView.as_view(), name="publish"),
    path("profiles/me/unpublish/", views.UnpublishView.as_view(), name="unpublish"),
    path("profiles/me/preview/", views.PreviewView.as_view(), name="preview"),
    path("profiles/me/photos/", views.PhotoUploadView.as_view(), name="photos"),
    path("profiles/me/photos/<str:kind>/", views.PhotoDeleteView.as_view(), name="photo-delete"),
    path("profiles/me/availability/", views.AvailabilityView.as_view(), name="availability"),
    path("profiles/me/skills/", views.SkillListCreateView.as_view(), name="skills"),
    path("profiles/me/skills/<int:pk>/", views.SkillDetailView.as_view(), name="skill-detail"),
    path("profiles/me/experiences/", views.ExperienceListCreateView.as_view(), name="experiences"),
    path("profiles/me/experiences/<int:pk>/", views.ExperienceDetailView.as_view(), name="experience-detail"),
    path("profiles/me/qualifications/", views.QualificationListCreateView.as_view(), name="qualifications"),
    path(
        "profiles/me/qualifications/<int:pk>/",
        views.QualificationDetailView.as_view(),
        name="qualification-detail",
    ),
    path(
        "profiles/me/qualifications/<int:pk>/document/",
        views.QualificationDocumentView.as_view(),
        name="qualification-document",
    ),
    path("profiles/me/languages/", views.LanguageListCreateView.as_view(), name="profile-languages"),
    path("profiles/me/languages/<int:pk>/", views.LanguageDetailView.as_view(), name="profile-language-detail"),
    path("profiles/me/service-areas/", views.ServiceAreaListCreateView.as_view(), name="service-areas"),
    path("profiles/me/service-areas/<int:pk>/", views.ServiceAreaDetailView.as_view(), name="service-area-detail"),
    # Portfolio
    path("profiles/me/portfolio/", portfolio.PortfolioListCreateView.as_view(), name="portfolio"),
    path("profiles/me/portfolio/reorder/", portfolio.PortfolioReorderView.as_view(), name="portfolio-reorder"),
    path("profiles/me/portfolio/<uuid:pk>/", portfolio.PortfolioDetailView.as_view(), name="portfolio-detail"),
    path(
        "profiles/me/portfolio/<uuid:pk>/media/", portfolio.PortfolioMediaUploadView.as_view(), name="portfolio-media"
    ),
    path(
        "profiles/me/portfolio/<uuid:pk>/media/<uuid:media_id>/",
        portfolio.PortfolioMediaDetailView.as_view(),
        name="portfolio-media-detail",
    ),
    path(
        "profiles/me/portfolio/<uuid:pk>/media/<uuid:media_id>/set-cover/",
        portfolio.PortfolioSetCoverView.as_view(),
        name="portfolio-set-cover",
    ),
    # Justificatif : titulaire ou administrateur
    path(
        "profiles/qualifications/<int:pk>/document/",
        views.QualificationDocumentDownloadView.as_view(),
        name="qualification-download",
    ),
    # Public
    path("profiles/<slug:slug>/", views.PublicProfileView.as_view(), name="public"),
    path("profiles/<slug:slug>/report/", views.ProfileReportView.as_view(), name="report"),
]
