import json

from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .models import Plan, Subscription, Transaction
from .serializers import PlanSerializer, SubscriptionSerializer, TransactionSerializer


class PaymentStatusView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        responses={
            200: inline_serializer(
                "PaymentStatus",
                {
                    "provider": serializers.CharField(),
                    "enabled": serializers.BooleanField(),
                    "test_mode": serializers.BooleanField(),
                    "message": serializers.CharField(),
                },
            )
        }
    )
    def get(self, request):
        return Response(services.provider_status())


class PlanListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlanSerializer
    pagination_class = None
    queryset = Plan.objects.filter(is_active=True)


class MySubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={
            200: inline_serializer(
                "MySubscription",
                {"current": SubscriptionSerializer(allow_null=True), "history": SubscriptionSerializer(many=True)},
            )
        }
    )
    def get(self, request):
        current = services.active_subscription(request.user)
        history = Subscription.objects.select_related("plan").filter(user=request.user)[:20]
        return Response(
            {
                "current": SubscriptionSerializer(current).data if current else None,
                "history": SubscriptionSerializer(history, many=True).data,
            }
        )

    @extend_schema(
        request=inline_serializer("AutoRenew", {"auto_renew": serializers.BooleanField()}),
        responses={200: SubscriptionSerializer},
    )
    def patch(self, request):
        subscription = services.set_auto_renew(request.user, bool(request.data.get("auto_renew")))
        return Response(SubscriptionSerializer(subscription).data)


class SubscribeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment_start"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer(
            "SubscribeRequest",
            {"plan": serializers.CharField(), "idempotency_key": serializers.CharField(required=False)},
        ),
        parameters=[OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER)],
        responses={
            201: inline_serializer(
                "SubscribeResult",
                {
                    "transaction": TransactionSerializer(allow_null=True),
                    "subscription": SubscriptionSerializer(allow_null=True),
                },
            )
        },
    )
    def post(self, request):
        plan = Plan.objects.filter(code=str(request.data.get("plan", ""))).first()
        if plan is None:
            from rest_framework.exceptions import NotFound

            raise NotFound("Formule introuvable.")
        key = request.headers.get("Idempotency-Key") or str(request.data.get("idempotency_key", ""))
        tx, subscription = services.subscribe(request.user, plan, key)
        return Response(
            {
                "transaction": TransactionSerializer(tx).data if tx else None,
                "subscription": SubscriptionSerializer(subscription).data if subscription else None,
            },
            status=status.HTTP_201_CREATED,
        )


class TransactionListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TransactionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Transaction.objects.none()
        return Transaction.objects.select_related("plan").filter(user=self.request.user)


class TransactionDetailView(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TransactionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Transaction.objects.none()
        return Transaction.objects.select_related("plan").filter(user=self.request.user)


class TestConfirmView(APIView):
    """Confirmation de TEST (PAYMENT_PROVIDER=test uniquement) ; la transaction reste marquée `is_test`."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=inline_serializer("TestConfirm", {"outcome": serializers.ChoiceField(choices=["succeeded", "failed"])}),
        responses={200: TransactionSerializer},
    )
    def post(self, request, pk):
        outcome = "failed" if request.data.get("outcome") == "failed" else "succeeded"
        return Response(TransactionSerializer(services.test_confirm(request.user, pk, outcome)).data)


class WebhookView(APIView):
    """
    Confirmation serveur-à-serveur du prestataire. Aucune authentification par session : la signature HMAC-SHA256
    du corps brut (en-tête `X-Signature: sha256=<hex>`) est la seule preuve acceptée.
    """

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_scope = "payment_webhook"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        request=inline_serializer(
            "PaymentWebhook",
            {
                "event_id": serializers.CharField(),
                "reference": serializers.CharField(),
                "status": serializers.ChoiceField(choices=["succeeded", "failed", "cancelled"]),
                "amount": serializers.IntegerField(),
                "currency": serializers.CharField(),
            },
        ),
        responses={200: inline_serializer("WebhookAck", {"status": serializers.CharField()})},
    )
    def post(self, request):
        body = request.body
        if not services.verify_signature(body, request.headers.get("X-Signature", "")):
            return Response(
                {"code": "invalid_signature", "message": "Signature invalide.", "fields": {}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            data = json.loads(body)
            event_id, reference = str(data["event_id"]), str(data["reference"])
        except (ValueError, KeyError, TypeError):
            return Response(
                {"code": "invalid_payload", "message": "Contenu invalide.", "fields": {}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        amount = data.get("amount")
        tx = services.settle(
            reference,
            str(data.get("status", "")),
            event_id,
            amount if isinstance(amount, int) else None,
            str(data.get("currency", "")),
            str(data.get("provider_reference", "")),
            str(data.get("reason", "")),
        )
        return Response({"status": tx.status})
