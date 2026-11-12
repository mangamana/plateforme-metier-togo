"""Logements : annonces des bailleurs, recherche, photos, demandes de visite, contact et modération."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.administration.models import AuditLog
from apps.housing.models import VisitRequest
from apps.notifications.models import Notification
from conftest import make_image_bytes

from .conftest import PROPERTIES, VISITS, as_user, slot


@pytest.mark.django_db
class TestProperties:
    def test_create_requires_login_and_verified_phone(self, api_client, make_user, house_payload):
        assert api_client.post(PROPERTIES, house_payload(), format="json").status_code == 401
        unverified = as_user(make_user(phone_verified=False))
        r = unverified.post(PROPERTIES, house_payload(), format="json")
        assert r.status_code == 403 and r.data["code"] == "phone_not_verified"

    def test_validation(self, landlord, house_payload):
        assert landlord.post(PROPERTIES, house_payload(title="abc"), format="json").status_code == 400
        assert landlord.post(PROPERTIES, house_payload(price=-1), format="json").status_code == 400
        assert landlord.post(PROPERTIES, house_payload(property_type="CASTLE"), format="json").status_code == 400
        assert landlord.post(PROPERTIES, house_payload(offer="GIFT"), format="json").status_code == 400

    def test_land_has_no_rooms_and_sale_has_no_deposit(self, landlord, house_payload):
        land = landlord.post(PROPERTIES, house_payload(property_type="LAND", offer="SALE"), format="json").data
        assert (land["bedrooms"], land["bathrooms"], land["deposit_months"], land["furnished"]) == (0, 0, 0, False)

    def test_drafts_are_private_and_published_are_public(self, api_client, landlord, other_api, house_payload):
        draft = landlord.post(PROPERTIES, house_payload(), format="json").data["id"]
        assert api_client.get(f"{PROPERTIES}{draft}/").status_code == 404
        assert other_api.get(f"{PROPERTIES}{draft}/").status_code == 404
        assert landlord.get(f"{PROPERTIES}{draft}/").status_code == 200
        assert api_client.get(PROPERTIES).data["count"] == 0
        landlord.post(f"{PROPERTIES}{draft}/publish/")
        assert api_client.get(PROPERTIES).data["count"] == 1

    def test_precise_address_is_private_to_the_owner(self, api_client, landlord, client_api, published_house):
        url = f"{PROPERTIES}{published_house}/"
        assert landlord.get(url).data["address_details"].startswith("Rue 123")
        assert api_client.get(url).data["address_details"] == ""
        assert client_api.get(url).data["address_details"] == ""
        assert all(p["address_details"] == "" for p in api_client.get(PROPERTIES).data["results"])

    def test_only_owner_can_edit_publish_or_close(self, landlord, other_api, published_house):
        url = f"{PROPERTIES}{published_house}/"
        assert other_api.patch(url, {"price": 1}, format="json").status_code == 404
        assert other_api.post(url + "close/").status_code == 404
        assert landlord.patch(url, {"price": 80000}, format="json").data["price"] == 80000

    def test_search_filters(self, api_client, landlord, house_payload):
        for payload in (
            house_payload(),
            house_payload(offer="SALE", property_type="LAND", title="Terrain de 600 m² à Kara", price=9000000),
            house_payload(
                property_type="ROOM",
                title="Chambre meublée près de l'université",
                price=20000,
                bedrooms=1,
                furnished=True,
                bathrooms=1,
            ),
        ):
            created = landlord.post(PROPERTIES, payload, format="json").data["id"]
            landlord.post(f"{PROPERTIES}{created}/publish/")
        assert api_client.get(PROPERTIES).data["count"] == 3
        assert api_client.get(PROPERTIES, {"offer": "SALE"}).data["count"] == 1
        assert api_client.get(PROPERTIES, {"type": "ROOM"}).data["count"] == 1
        assert api_client.get(PROPERTIES, {"price_max": 50000}).data["count"] == 1
        assert api_client.get(PROPERTIES, {"bedrooms_min": 3}).data["count"] == 1
        assert api_client.get(PROPERTIES, {"furnished": "true"}).data["count"] == 1
        assert api_client.get(PROPERTIES, {"q": "UNIVERSITE"}).data["count"] == 1  # insensible aux accents
        ordered = [p["price"] for p in api_client.get(PROPERTIES, {"ordering": "price"}).data["results"]]
        assert ordered == sorted(ordered)

    def test_photos_are_processed_limited_and_removable(self, landlord, other_api, published_house):
        url = f"{PROPERTIES}{published_house}/photos/"

        def upload(api, content=None, name="photo.jpg"):
            file = SimpleUploadedFile(name, content or make_image_bytes(), content_type="image/jpeg")
            return api.post(url, {"image": file}, format="multipart")

        first = upload(landlord)
        assert first.status_code == 201 and first.data["photos"][0]["url"].endswith(".webp")
        assert first.data["cover_url"]
        assert upload(landlord, content=b"pas une image").status_code == 400
        assert upload(other_api).status_code == 404
        for _ in range(7):
            assert upload(landlord).status_code == 201
        assert upload(landlord).status_code == 400  # 8 photos maximum
        photo_id = first.data["photos"][0]["id"]
        assert other_api.delete(f"{url}{photo_id}/").status_code == 404
        assert len(landlord.delete(f"{url}{photo_id}/").data["photos"]) == 7

    def test_closing_removes_from_public_and_declines_pending_visits(
        self, api_client, landlord, client_api, published_house
    ):
        visit = client_api.post(f"{PROPERTIES}{published_house}/visits/", {"scheduled_at": slot()}, format="json").data
        assert landlord.post(f"{PROPERTIES}{published_house}/close/").status_code == 200
        assert api_client.get(PROPERTIES).data["count"] == 0
        assert VisitRequest.objects.get(pk=visit["id"]).status == "DECLINED"
        assert landlord.patch(f"{PROPERTIES}{published_house}/", {"price": 1}, format="json").status_code == 400


@pytest.mark.django_db
class TestVisits:
    def ask(self, api, house, when=None, message=""):
        return api.post(
            f"{PROPERTIES}{house}/visits/", {"scheduled_at": when or slot(), "message": message}, format="json"
        )

    def test_basic_flow_and_address_reveal(self, landlord, client_api, published_house):
        created = self.ask(client_api, published_house, message="Je suis intéressée")
        assert created.status_code == 201 and created.data["status"] == "PENDING"
        assert created.data["address_details"] == ""  # pas d'adresse avant acceptation
        assert Notification.objects.filter(user=landlord.user, type="HOUSING").exists()
        incoming = landlord.get(VISITS, {"as": "owner"}).data["results"]
        assert incoming[0]["visitor_name"] == "Afi Cliente" and incoming[0]["address_details"].startswith("Rue 123")
        accepted = landlord.post(f"{VISITS}{created.data['id']}/accept/", {"note": "À samedi !"}, format="json")
        assert accepted.status_code == 200 and accepted.data["status"] == "ACCEPTED"
        mine = client_api.get(VISITS).data["results"][0]
        assert mine["address_details"].startswith("Rue 123") and mine["owner_note"] == "À samedi !"

    def test_rules(self, landlord, client_api, make_user, published_house, house_payload):
        assert self.ask(landlord, published_house).status_code == 403  # son propre logement
        assert self.ask(as_user(make_user(phone_verified=False)), published_house).status_code == 403
        assert self.ask(client_api, published_house, slot(days=-1)).status_code == 400  # passé
        assert self.ask(client_api, published_house, slot(hour=22)).status_code == 400  # hors horaires
        assert self.ask(client_api, published_house, slot(hour=6)).status_code == 400
        assert self.ask(client_api, published_house, slot(days=400)).status_code == 400  # trop éloigné
        draft = landlord.post(PROPERTIES, house_payload(), format="json").data["id"]
        assert self.ask(client_api, draft).status_code == 404

    def test_one_active_request_per_visitor(self, client_api, published_house):
        assert self.ask(client_api, published_house).status_code == 201
        again = self.ask(client_api, published_house, slot(days=4))
        assert again.status_code == 409 and again.data["code"] == "already_requested"

    def test_accepted_slots_cannot_overlap(self, landlord, client_api, other_api, make_user, published_house):
        first = self.ask(client_api, published_house, slot(hour=10)).data["id"]
        second = self.ask(other_api, published_house, slot(hour=10, minute=20))
        assert second.status_code == 201  # deux demandes en attente peuvent se chevaucher
        assert landlord.post(f"{VISITS}{first}/accept/", {}, format="json").status_code == 200
        conflict = landlord.post(f"{VISITS}{second.data['id']}/accept/", {}, format="json")
        assert conflict.status_code == 409 and conflict.data["code"] == "slot_unavailable"
        third = as_user(make_user())
        assert self.ask(third, published_house, slot(hour=10, minute=30)).status_code == 409  # trop proche de 10 h
        assert self.ask(third, published_house, slot(hour=11, minute=0)).status_code == 201  # 60 min plus tard : libre

    def test_only_owner_decides_and_only_visitor_cancels(self, landlord, client_api, other_api, published_house):
        vid = self.ask(client_api, published_house).data["id"]
        for api in (client_api, other_api):
            assert api.post(f"{VISITS}{vid}/accept/", {}, format="json").status_code == 404
            assert api.post(f"{VISITS}{vid}/decline/", {}, format="json").status_code == 404
        assert landlord.post(f"{VISITS}{vid}/cancel/").status_code == 404
        declined = landlord.post(f"{VISITS}{vid}/decline/", {"note": "Déjà loué"}, format="json")
        assert declined.data["status"] == "DECLINED"
        assert client_api.get(VISITS).data["results"][0]["address_details"] == ""  # le visiteur ne reçoit pas l'adresse
        assert landlord.post(f"{VISITS}{vid}/decline/", {}, format="json").status_code == 400
        vid2 = self.ask(client_api, published_house).data["id"]  # une nouvelle demande est possible après un refus
        assert client_api.post(f"{VISITS}{vid2}/cancel/").data["status"] == "CANCELLED"

    def test_cancelled_after_acceptance_frees_the_slot(self, landlord, client_api, other_api, published_house):
        vid = self.ask(client_api, published_house, slot(hour=14)).data["id"]
        landlord.post(f"{VISITS}{vid}/accept/", {}, format="json")
        assert self.ask(other_api, published_house, slot(hour=14)).status_code == 409
        client_api.post(f"{VISITS}{vid}/cancel/")
        assert self.ask(other_api, published_house, slot(hour=14)).status_code == 201

    def test_contact_conversation_is_private_and_idempotent(self, landlord, client_api, other_api, published_house):
        url = f"{PROPERTIES}{published_house}/contact/"
        first = client_api.post(url)
        assert first.status_code == 201
        assert client_api.post(url).data["conversation"] == first.data["conversation"]
        assert landlord.post(url).status_code == 403
        conversation = first.data["conversation"]
        assert (
            client_api.post(
                f"/api/v1/conversations/{conversation}/messages/", {"body": "Bonjour, toujours libre ?"}, format="json"
            ).status_code
            == 201
        )
        summary = landlord.get("/api/v1/conversations/").data["results"][0]["request"]
        assert summary["kind"] == "property" and summary["is_mine"] is True
        assert other_api.get(f"/api/v1/conversations/{conversation}/").status_code == 404


@pytest.mark.django_db
class TestModeration:
    def test_admin_suspension_and_restoration(self, plain_admin, landlord, api_client, published_house):
        url = f"/api/v1/admin/moderation/property/{published_house}/hide/"
        assert plain_admin.post(url, {}, format="json").status_code == 400
        assert plain_admin.post(url, {"reason": "Annonce frauduleuse"}, format="json").status_code == 200
        assert api_client.get(PROPERTIES).data["count"] == 0
        r = landlord.post(f"{PROPERTIES}{published_house}/publish/")
        assert r.status_code == 403 and r.data["code"] == "suspended_by_admin"
        assert AuditLog.objects.filter(action="property.suspended_by_admin").exists()
        assert plain_admin.post(url.replace("hide", "restore"), {}, format="json").status_code == 200
        assert api_client.get(PROPERTIES).data["count"] == 1

    def test_admin_housing_list_and_access(self, plain_admin, landlord, published_house):
        assert landlord.get("/api/v1/admin/housing/").status_code == 403
        rows = plain_admin.get("/api/v1/admin/housing/").data["results"]
        assert rows[0]["detail_path"] == f"/logements/{published_house}"
        done = plain_admin.post(f"/api/v1/admin/housing/{published_house}/suspend/", {"reason": "x"}, format="json")
        assert done.status_code == 200 and done.data["status"] == "SUSPENDED"

    def test_report_a_property(self, client_api, landlord, published_house):
        payload = {"target_type": "property", "target_id": published_house, "category": "SCAM", "description": "Faux"}
        assert client_api.post("/api/v1/reports/", payload, format="json").status_code == 201
        assert client_api.post("/api/v1/reports/", payload, format="json").status_code == 409
        assert landlord.post("/api/v1/reports/", payload, format="json").status_code == 400
