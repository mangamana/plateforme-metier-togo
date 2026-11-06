from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("billing/status/", views.PaymentStatusView.as_view(), name="status"),
    path("billing/plans/", views.PlanListView.as_view(), name="plans"),
    path("billing/subscription/", views.MySubscriptionView.as_view(), name="subscription"),
    path("billing/subscribe/", views.SubscribeView.as_view(), name="subscribe"),
    path("billing/transactions/", views.TransactionListView.as_view(), name="transactions"),
    path("billing/transactions/<uuid:pk>/", views.TransactionDetailView.as_view(), name="transaction"),
    path("billing/transactions/<uuid:pk>/test-confirm/", views.TestConfirmView.as_view(), name="test-confirm"),
    path("billing/webhook/", views.WebhookView.as_view(), name="webhook"),
]
