"""Aide à domicile : fiches, consentement, confidentialité du numéro, retrait et modération."""

import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.administration.models import AuditLog
from apps.domestic.models import DomesticOffer
from conftest import login

OFFERS = "/api/v1/domestic/offers/"
MINE = OFFERS + "mine/"


def as_user(user):
    api = APIClient()
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def worker(make_user):
    return as_user(make_user(first_name="Ama", last_name="Ménagère"))


@pytest.fixture
def employer(make_user):
    return as_user(make_user(first_name="Kofi", last_name="Employeur"))


@pytest.fixture
def plain_admin(make_user):
    return as_user(make_user(roles=("ADMIN",)))


@pytest.fixture
def payload():
    def _payload(**overrides):
        data = {
            "provider_type": "PERSON",
            "display_name": "Ama, ménagère expérimentée",
            "services": ["HOUSEKEEPING", "COOKING"],
            "description": "Sérieuse, 8 ans d'expérience, références disponibles.",
            "experience_years": 8,
            "availability": "DAILY",
            "expected_pay": 40000,
            "pay_period": "MONTH",
            "neighborhood": "Bè",
            "languages": "Français, Éwé",
            "contact_phone": "90 12 34 56",
            "has_whatsapp": True,
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def published(worker, payload):
    assert worker.put(MINE, payload(), format="json").status_code == 201
    assert worker.post(MINE + "publish/", {"consent": True}, format="json").status_code == 200
    return DomesticOffer.objects.get(owner=worker.user)


@pytest.mark.django_db
class TestOffer:
    def test_catalogue_of_services(self, api_client):
        codes = [s["code"] for s in api_client.get("/api/v1/domestic/services/").data]
        assert "HOUSEKEEPING" in codes and "CHILDCARE" in codes

    def test_requires_login_and_verified_phone(self, api_client, make_user, payload):
        assert api_client.put(MINE, payload(), format="json").status_code == 401
        unverified = as_user(make_user(phone_verified=False))
        r = unverified.put(MINE, payload(), format="json")
        assert r.status_code == 403 and r.data["code"] == "phone_not_verified"

    def test_validation(self, worker, payload):
        assert worker.put(MINE, payload(services=[]), format="json").status_code == 400
        assert worker.put(MINE, payload(services=["MAGIE"]), format="json").status_code == 400
        assert worker.put(MINE, payload(contact_phone="abc"), format="json").status_code == 400
        assert worker.put(MINE, payload(expected_pay=30000, pay_period=""), format="json").status_code == 400
        assert worker.put(MINE, payload(display_name="A"), format="json").status_code == 400

    def test_phone_is_normalized_and_one_offer_per_account(self, worker, payload):
        created = worker.put(MINE, payload(), format="json")
        assert created.status_code == 201 and created.data["contact_phone"] == "+22890123456"
        assert created.data["status"] == "DRAFT" and created.data["phone_visible"] is True  # propriétaire
        updated = worker.put(MINE, {"neighborhood": "Tokoin"}, format="json")  # mise à jour partielle
        assert updated.status_code == 200 and updated.data["neighborhood"] == "Tokoin"
        assert DomesticOffer.objects.count() == 1

    def test_publication_requires_explicit_consent(self, worker, payload):
        worker.put(MINE, payload(), format="json")
        for body in ({}, {"consent": False}, {"consent": "oui"}):
            r = worker.post(MINE + "publish/", body, format="json")
            assert r.status_code == 400 and "consent" in r.data["fields"]
        ok = worker.post(MINE + "publish/", {"consent": True}, format="json")
        assert ok.status_code == 200 and ok.data["status"] == "PUBLISHED"
        assert DomesticOffer.objects.get().phone_consent_at is not None

    def test_database_refuses_a_published_offer_without_consent(self, worker, payload):
        worker.put(MINE, payload(), format="json")
        with pytest.raises(IntegrityError), transaction.atomic():
            DomesticOffer.objects.filter(owner=worker.user).update(status="PUBLISHED")

    def test_resending_the_same_number_keeps_the_offer_published(self, worker, published):
        r = worker.put(MINE, {"contact_phone": "+22890123456", "neighborhood": "Tokoin"}, format="json")
        assert r.data["status"] == "PUBLISHED" and r.data["neighborhood"] == "Tokoin"

    def test_changing_the_number_requires_a_new_consent(self, worker, published):
        r = worker.put(MINE, {"contact_phone": "91 00 00 01"}, format="json")
        assert r.data["status"] == "DRAFT" and r.data["contact_phone"] == "+22891000001"
        assert DomesticOffer.objects.get().phone_consent_at is None


@pytest.mark.django_db
class TestPrivacy:
    def test_anonymous_sees_the_card_but_never_the_number(self, api_client, published):
        card = api_client.get(OFFERS).data["results"][0]
        assert card["contact_phone"] == "" and card["phone_visible"] is False
        assert card["phone_hint"].startswith("+228") and "123456" not in card["phone_hint"]
        assert "123456" not in str(api_client.get(f"{OFFERS}{published.pk}/").data)

    def test_verified_members_see_the_number(self, employer, published):
        card = employer.get(OFFERS).data["results"][0]
        assert card["contact_phone"] == "+22890123456" and card["phone_visible"] is True
        assert employer.get(f"{OFFERS}{published.pk}/").data["contact_phone"] == "+22890123456"

    def test_unverified_members_do_not_see_the_number(self, make_user, published):
        unverified = as_user(make_user(phone_verified=False))
        assert unverified.get(OFFERS).data["results"][0]["contact_phone"] == ""

    def test_drafts_paused_and_other_people_data(self, api_client, worker, employer, payload):
        worker.put(MINE, payload(), format="json")
        assert api_client.get(OFFERS).data["count"] == 0
        offer = DomesticOffer.objects.get()
        assert api_client.get(f"{OFFERS}{offer.pk}/").status_code == 404
        assert employer.get(f"{OFFERS}{offer.pk}/").status_code == 404
        assert worker.get(f"{OFFERS}{offer.pk}/").status_code == 200
        assert employer.get(MINE).data is None  # chacun ne voit que sa propre fiche
        worker.post(MINE + "publish/", {"consent": True}, format="json")
        assert api_client.get(OFFERS).data["count"] == 1
        assert worker.post(MINE + "pause/").data["status"] == "PAUSED"
        assert api_client.get(OFFERS).data["count"] == 0
        assert employer.post(MINE + "pause/").status_code == 404

    def test_withdrawal_deletes_the_data(self, worker, api_client, published):
        assert worker.delete(MINE).status_code == 204
        assert not DomesticOffer.objects.exists()
        assert api_client.get(OFFERS).data["count"] == 0
        assert worker.delete(MINE).status_code == 404

    def test_search_filters(self, api_client, worker, make_user, payload):
        worker.put(MINE, payload(), format="json")
        worker.post(MINE + "publish/", {"consent": True}, format="json")
        other = as_user(make_user())
        other.put(
            MINE,
            payload(
                display_name="Agence Bonne Maison",
                provider_type="AGENCY",
                services=["CHILDCARE", "ELDERLY_CARE"],
                availability="LIVE_IN",
                expected_pay=None,
                pay_period="",
                contact_phone="92 22 22 22",
            ),
            format="json",
        )
        other.post(MINE + "publish/", {"consent": True}, format="json")
        assert api_client.get(OFFERS).data["count"] == 2
        assert api_client.get(OFFERS, {"service": "CHILDCARE"}).data["count"] == 1
        assert api_client.get(OFFERS, {"availability": "DAILY"}).data["count"] == 1
        assert api_client.get(OFFERS, {"type": "AGENCY"}).data["count"] == 1
        assert api_client.get(OFFERS, {"q": "MENAGERE"}).data["count"] == 1  # insensible aux accents
        assert api_client.get(OFFERS, {"q": "introuvable"}).data["count"] == 0


@pytest.mark.django_db
class TestModeration:
    def test_admin_suspension_hides_and_blocks_republication(self, plain_admin, worker, api_client, published):
        url = f"/api/v1/admin/moderation/domestic_offer/{published.pk}/hide/"
        assert plain_admin.post(url, {}, format="json").status_code == 400
        assert plain_admin.post(url, {"reason": "Faux numéro"}, format="json").status_code == 200
        assert api_client.get(OFFERS).data["count"] == 0
        r = worker.post(MINE + "publish/", {"consent": True}, format="json")
        assert r.status_code == 403 and r.data["code"] == "suspended_by_admin"
        assert AuditLog.objects.filter(action="domestic.suspended_by_admin").exists()
        assert plain_admin.post(url.replace("hide", "restore"), {}, format="json").status_code == 200
        assert api_client.get(OFFERS).data["count"] == 1

    def test_admin_list_never_exposes_the_number(self, plain_admin, employer, published):
        assert employer.get("/api/v1/admin/domestic/").status_code == 403
        data = plain_admin.get("/api/v1/admin/domestic/").data["results"]
        assert data[0]["title"] == published.display_name and "90123456" not in str(data)
        assert plain_admin.get("/api/v1/admin/domestic/", {"q": "90123456"}).data["count"] == 0

    def test_report_an_offer(self, employer, worker, published):
        payload = {"target_type": "domestic_offer", "target_id": str(published.pk), "category": "SCAM"}
        assert employer.post("/api/v1/reports/", payload, format="json").status_code == 201
        assert worker.post("/api/v1/reports/", payload, format="json").status_code == 400
