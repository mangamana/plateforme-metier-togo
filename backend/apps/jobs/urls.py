from django.urls import path

from . import views
from .models import Opportunity

app_name = "jobs"


def action(name: str):
    return views.OpportunityActionView.as_view(action_name=name)


def app_action(name: str):
    return views.ApplicationActionView.as_view(action_name=name)


def family(prefix: str, kind: str, label: str) -> list:
    """Routes d'une famille : `/jobs/…` (offres d'emploi) ou `/missions/…` (missions ponctuelles)."""
    return [
        path(f"{prefix}/", views.OpportunityListCreateView.as_view(kind=kind), name=f"{label}-list"),
        path(f"{prefix}/mine/", views.MyOpportunitiesView.as_view(), name=f"{label}-mine"),
        path(f"{prefix}/mine/stats/", views.MyStatsView.as_view(), name=f"{label}-stats"),
        path(f"{prefix}/<uuid:pk>/", views.OpportunityDetailView.as_view(), name=f"{label}-detail"),
        path(f"{prefix}/<uuid:pk>/publish/", action("publish"), name=f"{label}-publish"),
        path(f"{prefix}/<uuid:pk>/suspend/", action("suspend"), name=f"{label}-suspend"),
        path(f"{prefix}/<uuid:pk>/resume/", action("resume"), name=f"{label}-resume"),
        path(f"{prefix}/<uuid:pk>/fill/", action("mark_filled"), name=f"{label}-fill"),
        path(f"{prefix}/<uuid:pk>/cancel/", action("cancel"), name=f"{label}-cancel"),
        path(f"{prefix}/<uuid:pk>/archive/", action("archive"), name=f"{label}-archive"),
        path(
            f"{prefix}/<uuid:pk>/applications/",
            views.OpportunityApplicationsView.as_view(),
            name=f"{label}-applications",
        ),
    ]


def applications(prefix: str, kind: str, label: str) -> list:
    return [
        path(f"{prefix}/", views.MyApplicationsView.as_view(kind=kind), name=f"{label}-mine"),
        path(f"{prefix}/<uuid:pk>/", views.ApplicationDetailView.as_view(), name=f"{label}-detail"),
        path(f"{prefix}/<uuid:pk>/review/", app_action("review"), name=f"{label}-review"),
        path(f"{prefix}/<uuid:pk>/shortlist/", app_action("shortlist"), name=f"{label}-shortlist"),
        path(f"{prefix}/<uuid:pk>/accept/", app_action("accept"), name=f"{label}-accept"),
        path(f"{prefix}/<uuid:pk>/reject/", app_action("reject"), name=f"{label}-reject"),
        path(f"{prefix}/<uuid:pk>/withdraw/", app_action("withdraw"), name=f"{label}-withdraw"),
        path(f"{prefix}/<uuid:pk>/note/", views.ApplicationNoteView.as_view(), name=f"{label}-note"),
        path(f"{prefix}/<uuid:pk>/cv/", views.ApplicationCvView.as_view(), name=f"{label}-cv"),
    ]


urlpatterns = [
    *family("jobs", Opportunity.Kind.JOB, "job"),
    *family("missions", Opportunity.Kind.MISSION, "mission"),
    *applications("job-applications", Opportunity.Kind.JOB, "job-application"),
    *applications("mission-applications", Opportunity.Kind.MISSION, "mission-application"),
    path("interviews/", views.InterviewListCreateView.as_view(), name="interviews"),
    path("interviews/<uuid:pk>/respond/", views.InterviewRespondView.as_view(), name="interview-respond"),
    path("interviews/<uuid:pk>/cancel/", views.InterviewCancelView.as_view(), name="interview-cancel"),
    path("availability/", views.MyAvailabilityView.as_view(), name="availability"),
    path("availability/professionals/", views.AvailableProfessionalsView.as_view(), name="available-professionals"),
    path("recruiters/<slug:slug>/", views.RecruiterPublicView.as_view(), name="recruiter"),
]
