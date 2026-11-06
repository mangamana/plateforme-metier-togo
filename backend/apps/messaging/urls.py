from django.urls import path

from . import views

app_name = "messaging"

urlpatterns = [
    path("conversations/", views.ConversationListCreateView.as_view(), name="conversations"),
    path("conversations/<uuid:pk>/", views.ConversationDetailView.as_view(), name="conversation"),
    path("conversations/<uuid:pk>/messages/", views.MessageListCreateView.as_view(), name="messages"),
    path("conversations/<uuid:pk>/read/", views.MarkReadView.as_view(), name="read"),
    path("conversations/<uuid:pk>/audio/", views.AudioMessageView.as_view(), name="audio"),
    path("conversations/<uuid:pk>/report/", views.ConversationReportView.as_view(), name="report"),
    path("messages/unread-count/", views.UnreadCountView.as_view(), name="unread-count"),
    path("messages/attachments/<uuid:attachment_id>/", views.AttachmentDownloadView.as_view(), name="attachment"),
    path("blocks/", views.BlockListCreateView.as_view(), name="blocks"),
    path("blocks/<uuid:user_id>/", views.BlockDeleteView.as_view(), name="unblock"),
]
