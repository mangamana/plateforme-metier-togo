"""Abonnements et paiements : idempotence, signature, rejeu, montant, environnement de test, administration."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billing import services
from apps.billing.models import Plan, ProviderEvent, Subscription, Transaction
from conftest import login

BILLING = "/api/v1/billing/"
SECRET = "secret-de-test-webhook"


def as_user(user):
    api = APIClient()
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def member(make_user):
    return as_user(make_user())


@pytest.fixture
def admin_api(make_user):
    return as_user(make_user(roles=("ADMIN",)))


@pytest.fixture
def paid_plan(db):
    return Plan.objects.create(code="pro", name="Pro", price=5000, duration_days=30, features="A\nB")


@pytest.fixture
def test_mode(settings):
    settings.PAYMENT_PROVIDER = "test"
    settings.PAYMENT_WEBHOOK_SECRET = SECRET


def webhook(client, reference, status="succeeded", amount=5000, currency="XOF", event_id="evt-1", signature=None):
    body = json.dumps(
        {"event_id": event_id, "reference": reference, "status": status, "amount": amount, "currency": currency}
    ).encode()
    header = services.sign(body) if signature is None else signature
    return client.post(BILLING + "webhook/", data=body, content_type="application/json", HTTP_X_SIGNATURE=header)


@pytest.mark.django_db
class TestPlansAndFreeSubscription:
    def test_status_is_explicit_without_provider(self, api_client):
        data = api_client.get(BILLING + "status/").data
        assert data["enabled"] is False and "pas encore activé" in data["message"]

    def test_default_free_plan_and_public_listing(self, api_client, paid_plan):
        codes = [p["code"] for p in api_client.get(BILLING + "plans/").data]
        assert codes == ["gratuit", "pro"] or set(codes) == {"gratuit", "pro"}
        assert api_client.get(BILLING + "plans/").data[0]["feature_list"] is not None

    def test_inactive_plan_is_hidden_and_unsubscribable(self, api_client, member, paid_plan):
        paid_plan.is_active = False
        paid_plan.save()
        assert "pro" not in [p["code"] for p in api_client.get(BILLING + "plans/").data]
        assert member.post(BILLING + "subscribe/", {"plan": "pro"}, format="json").status_code == 404

    def test_free_plan_activates_without_any_transaction(self, member):
        r = member.post(BILLING + "subscribe/", {"plan": "gratuit"}, format="json")
        assert r.status_code == 201 and r.data["transaction"] is None
        assert r.data["subscription"]["status"] == "ACTIVE"
        assert Transaction.objects.count() == 0
        current = member.get(BILLING + "subscription/").data["current"]
        assert current["plan"]["code"] == "gratuit"

    def test_authentication_required(self, api_client):
        assert api_client.post(BILLING + "subscribe/", {"plan": "gratuit"}, format="json").status_code == 401
        assert api_client.get(BILLING + "subscription/").status_code == 401
        assert api_client.get(BILLING + "transactions/").status_code == 401


@pytest.mark.django_db
class TestPaidSubscription:
    def test_without_provider_nothing_is_simulated(self, member, paid_plan):
        r = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "k1"}, format="json")
        assert r.status_code == 503 and r.data["code"] == "payments_not_configured"
        assert Transaction.objects.count() == 0 and Subscription.objects.count() == 0

    def test_idempotent_creation(self, member, paid_plan, test_mode):
        first = member.post(BILLING + "subscribe/", {"plan": "pro"}, format="json", HTTP_IDEMPOTENCY_KEY="abc")
        again = member.post(BILLING + "subscribe/", {"plan": "pro"}, format="json", HTTP_IDEMPOTENCY_KEY="abc")
        assert first.status_code == again.status_code == 201
        assert first.data["transaction"]["id"] == again.data["transaction"]["id"]
        assert Transaction.objects.count() == 1
        assert first.data["transaction"]["status"] == "PENDING" and first.data["transaction"]["is_test"] is True
        assert first.data["transaction"]["amount"] == 5000  # le montant vient du serveur, jamais du client

    def test_same_key_for_another_plan_conflicts_and_key_is_required(self, member, paid_plan, test_mode):
        other = Plan.objects.create(code="premium", name="Premium", price=9000)
        member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "k"}, format="json")
        assert (
            member.post(BILLING + "subscribe/", {"plan": other.code, "idempotency_key": "k"}, format="json").status_code
            == 409
        )
        assert member.post(BILLING + "subscribe/", {"plan": "pro"}, format="json").status_code == 400

    def test_client_cannot_choose_the_amount(self, member, paid_plan, test_mode):
        r = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "x", "amount": 1}, format="json")
        assert r.data["transaction"]["amount"] == 5000

    def test_test_confirmation_activates_a_test_subscription(self, member, paid_plan, test_mode):
        tx = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "t"}, format="json").data[
            "transaction"
        ]
        done = member.post(f"{BILLING}transactions/{tx['id']}/test-confirm/", {}, format="json")
        assert done.status_code == 200 and done.data["status"] == "SUCCEEDED" and done.data["is_test"] is True
        current = member.get(BILLING + "subscription/").data["current"]
        assert current["plan"]["code"] == "pro" and current["is_test"] is True

    def test_test_confirmation_disabled_outside_test_mode(self, member, paid_plan, settings):
        settings.PAYMENT_PROVIDER = "test"
        tx = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "t"}, format="json").data[
            "transaction"
        ]
        settings.PAYMENT_PROVIDER = "none"
        r = member.post(f"{BILLING}transactions/{tx['id']}/test-confirm/", {}, format="json")
        assert r.status_code == 403 and r.data["code"] == "test_mode_disabled"

    def test_transactions_are_private(self, member, make_user, paid_plan, test_mode):
        tx = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "p"}, format="json").data[
            "transaction"
        ]
        stranger = as_user(make_user())
        assert stranger.get(f"{BILLING}transactions/{tx['id']}/").status_code == 404
        assert stranger.post(f"{BILLING}transactions/{tx['id']}/test-confirm/", {}, format="json").status_code == 404
        assert stranger.get(BILLING + "transactions/").data["count"] == 0
        assert member.get(BILLING + "transactions/").data["count"] == 1


@pytest.mark.django_db
class TestWebhook:
    @pytest.fixture
    def pending(self, member, paid_plan, test_mode):
        data = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "w"}, format="json").data
        return Transaction.objects.get(pk=data["transaction"]["id"])

    def test_refused_when_no_secret_is_configured(self, api_client, settings, pending):
        settings.PAYMENT_WEBHOOK_SECRET = ""
        assert webhook(api_client, pending.reference, signature="sha256=x").status_code == 503

    def test_bad_or_missing_signature_is_refused(self, api_client, pending):
        assert webhook(api_client, pending.reference, signature="sha256=deadbeef").status_code == 401
        assert webhook(api_client, pending.reference, signature="").status_code == 401
        pending.refresh_from_db()
        assert pending.status == "PENDING" and Subscription.objects.count() == 0

    def test_valid_confirmation_activates_the_subscription_once(self, api_client, pending):
        assert webhook(api_client, pending.reference).status_code == 200
        replay = webhook(api_client, pending.reference)  # même événement rejoué
        assert replay.status_code == 200
        pending.refresh_from_db()
        assert pending.status == "SUCCEEDED" and Subscription.objects.filter(user=pending.user).count() == 1
        assert ProviderEvent.objects.count() == 1
        # un autre événement sur une transaction déjà réglée est ignoré
        assert webhook(api_client, pending.reference, event_id="evt-2").status_code == 200
        assert Subscription.objects.filter(user=pending.user).count() == 1

    def test_amount_or_currency_mismatch_fails_the_transaction(self, api_client, pending):
        assert webhook(api_client, pending.reference, amount=1).status_code == 200
        pending.refresh_from_db()
        assert pending.status == "FAILED" and Subscription.objects.count() == 0

    def test_failed_payment_and_unknown_reference(self, api_client, pending):
        assert webhook(api_client, pending.reference, status="failed", event_id="evt-f").status_code == 200
        pending.refresh_from_db()
        assert pending.status == "FAILED" and Subscription.objects.count() == 0
        assert webhook(api_client, "TXINCONNU", event_id="evt-x").status_code == 404

    def test_invalid_payload(self, api_client, pending):
        body = b"pas du json"
        r = api_client.post(
            BILLING + "webhook/", data=body, content_type="application/json", HTTP_X_SIGNATURE=services.sign(body)
        )
        assert r.status_code == 400


@pytest.mark.django_db
class TestLifecycle:
    def test_renewal_extends_and_plan_change_replaces(self, member, paid_plan, test_mode):
        for key in ("r1", "r2"):
            tx = member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": key}, format="json").data[
                "transaction"
            ]
            member.post(f"{BILLING}transactions/{tx['id']}/test-confirm/", {}, format="json")
        history = Subscription.objects.filter(user=member.user, plan=paid_plan).order_by("starts_at")
        assert history.count() == 2
        assert history[1].starts_at == history[0].ends_at  # la période suit l'actuelle
        assert Subscription.objects.filter(user=member.user, status="ACTIVE").count() == 1
        member.post(BILLING + "subscribe/", {"plan": "gratuit"}, format="json")
        assert Subscription.objects.get(user=member.user, status="ACTIVE").plan.code == "gratuit"

    def test_expiry_and_reminder_are_idempotent(self, member, paid_plan):
        now = timezone.now()
        soon = Subscription.objects.create(
            user=member.user, plan=paid_plan, starts_at=now - timedelta(days=26), ends_at=now + timedelta(days=4)
        )
        assert services.expire_overdue() == {"expired": 0, "reminded": 1}
        assert services.expire_overdue() == {"expired": 0, "reminded": 0}
        Subscription.objects.filter(pk=soon.pk).update(ends_at=now - timedelta(hours=1))
        assert services.expire_overdue()["expired"] == 1
        soon.refresh_from_db()
        assert soon.status == "EXPIRED"
        assert services.active_subscription(member.user) is None

    def test_auto_renew_flag(self, member, make_user):
        member.post(BILLING + "subscribe/", {"plan": "gratuit"}, format="json")
        r = member.patch(BILLING + "subscription/", {"auto_renew": True}, format="json")
        assert r.status_code == 200 and r.data["auto_renew"] is True
        nobody = as_user(make_user())
        assert nobody.patch(BILLING + "subscription/", {"auto_renew": True}, format="json").status_code == 400


@pytest.mark.django_db
class TestAdminPlans:
    def test_access_control(self, member, api_client):
        assert api_client.get("/api/v1/admin/plans/").status_code == 401
        assert member.get("/api/v1/admin/plans/").status_code == 403
        assert member.get("/api/v1/admin/transactions/").status_code == 403

    def test_create_update_archive_and_audit(self, admin_api):
        from apps.administration.models import AuditLog

        created = admin_api.post(
            "/api/v1/admin/plans/",
            {"code": "Entreprise Plus", "name": "Entreprise+", "price": 25000, "duration_days": 90, "features": "x\ny"},
            format="json",
        )
        assert created.status_code == 201 and created.data["code"] == "entreprise-plus"
        pk = created.data["id"]
        assert (
            admin_api.post(
                "/api/v1/admin/plans/", {"code": "entreprise-plus", "name": "Autre"}, format="json"
            ).status_code
            == 400
        )
        assert admin_api.patch(f"/api/v1/admin/plans/{pk}/", {"price": -1}, format="json").status_code == 400
        updated = admin_api.patch(f"/api/v1/admin/plans/{pk}/", {"price": 20000, "is_active": False}, format="json")
        assert updated.status_code == 200 and updated.data["price"] == 20000 and updated.data["is_active"] is False
        assert AuditLog.objects.filter(action__in=["plan.created", "plan.updated"]).count() == 2

    def test_admin_lists_transactions_read_only(self, admin_api, member, paid_plan, test_mode):
        member.post(BILLING + "subscribe/", {"plan": "pro", "idempotency_key": "z"}, format="json")
        rows = admin_api.get("/api/v1/admin/transactions/").data["results"]
        assert rows[0]["is_test"] is True and "idempotency_key" not in rows[0]
        assert admin_api.post("/api/v1/admin/transactions/", {}, format="json").status_code == 405
