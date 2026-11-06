from django.urls import path

from . import views

app_name = "quotes"

urlpatterns = [
    path("proposals/", views.ProposalListCreateView.as_view(), name="list"),
    path("proposals/<uuid:pk>/", views.ProposalDetailView.as_view(), name="detail"),
    path("proposals/<uuid:pk>/accept/", views.ProposalDecisionView.as_view(action_name="accept"), name="accept"),
    path("proposals/<uuid:pk>/reject/", views.ProposalDecisionView.as_view(action_name="reject"), name="reject"),
    path("proposals/<uuid:pk>/withdraw/", views.ProposalDecisionView.as_view(action_name="withdraw"), name="withdraw"),
    path("proposals/<uuid:pk>/attachment/", views.ProposalAttachmentView.as_view(), name="attachment"),
]
