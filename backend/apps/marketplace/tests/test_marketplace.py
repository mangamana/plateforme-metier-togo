"""Marketplace : annonces, réservations sans chevauchement, contact et modération."""

import io

import pytest
from django.db import IntegrityError, transaction

from apps.administration.models import AuditLog
from apps.marketplace.models import Listing, Reservation
from conftest import make_image_bytes

from .conftest import LISTINGS, RESERVATIONS, as_user, day


@pytest.mark.django_db
class TestListings:
    def test_create_requires_login_and_verified_phone(self, api_client, make_user, listing_payload):
        assert api_client.post(LISTINGS, listing_payload(), format="json").status_code == 401
        unverified = as_user(make_user(phone_verified=False))
        r = unverified.post(LISTINGS, listing_payload(), format="json")
        assert r.status_code == 403 and r.data["code"] == "phone_not_verified"

    def test_create_validates_and_starts_as_draft(self, owner_api, listing_payload):
        assert owner_api.post(LISTINGS, listing_payload(title="abc"), format="json").status_code == 400
        assert owner_api.post(LISTINGS, listing_payload(price=-5), format="json").status_code == 400
        rental_without_period = owner_api.post(LISTINGS, listing_payload(kind="RENTAL"), format="json")
        assert rental_without_period.status_code == 400
        created = owner_api.post(LISTINGS, listing_payload(), format="json")
        assert created.status_code == 201
        assert created.data["status"] == "DRAFT" and created.data["is_mine"] is True

    def test_sale_never_keeps_a_rental_period(self, owner_api, listing_payload):
        created = owner_api.post(LISTINGS, listing_payload(rental_period="DAY"), format="json")
        assert created.status_code == 201 and created.data["rental_period"] == ""

    def test_drafts_are_private_and_published_are_public(self, api_client, owner_api, other_api, listing_payload):
        draft = owner_api.post(LISTINGS, listing_payload(), format="json").data["id"]
        assert api_client.get(f"{LISTINGS}{draft}/").status_code == 404
        assert other_api.get(f"{LISTINGS}{draft}/").status_code == 404
        assert owner_api.get(f"{LISTINGS}{draft}/").status_code == 200
        assert api_client.get(LISTINGS).data["count"] == 0
        owner_api.post(f"{LISTINGS}{draft}/publish/")
        assert api_client.get(LISTINGS).data["count"] == 1
        assert api_client.get(f"{LISTINGS}{draft}/").status_code == 200

    def test_only_owner_can_edit_publish_or_close(self, owner_api, other_api, published_sale):
        url = f"{LISTINGS}{published_sale}/"
        assert other_api.patch(url, {"price": 1}, format="json").status_code == 404
        assert other_api.post(url + "close/").status_code == 404
        assert owner_api.patch(url, {"price": 140000}, format="json").data["price"] == 140000

    def test_search_filters_are_applied_by_the_server(self, api_client, owner_api, published_sale, published_rental):
        assert api_client.get(LISTINGS, {"kind": "RENTAL"}).data["count"] == 1
        assert api_client.get(LISTINGS, {"q": "BETONNIERE"}).data["count"] == 1  # insensible à la casse et aux accents
        assert api_client.get(LISTINGS, {"price_min": 100000}).data["count"] == 1
        assert api_client.get(LISTINGS, {"price_max": 9000}).data["count"] == 1
        assert api_client.get(LISTINGS, {"q": "introuvable-xyz"}).data["count"] == 0
        ordered = api_client.get(LISTINGS, {"ordering": "price"}).data["results"]
        assert [r["price"] for r in ordered] == sorted(r["price"] for r in ordered)

    def test_close_removes_from_public_and_cannot_edit(self, api_client, owner_api, published_sale):
        assert owner_api.post(f"{LISTINGS}{published_sale}/close/").status_code == 200
        assert api_client.get(LISTINGS).data["count"] == 0
        assert owner_api.patch(f"{LISTINGS}{published_sale}/", {"price": 1}, format="json").status_code == 400

    def test_cover_image_is_processed(self, owner_api, published_sale):
        from django.core.files.uploadedfile import SimpleUploadedFile

        file = SimpleUploadedFile("photo.jpg", make_image_bytes(), content_type="image/jpeg")
        r = owner_api.post(f"{LISTINGS}{published_sale}/cover/", {"image": file}, format="multipart")
        assert r.status_code == 200 and r.data["cover_url"].endswith(".webp")
        fake = SimpleUploadedFile("faux.jpg", io.BytesIO(b"pas une image").read(), content_type="image/jpeg")
        bad = owner_api.post(f"{LISTINGS}{published_sale}/cover/", {"image": fake}, format="multipart")
        assert bad.status_code == 400


@pytest.mark.django_db
class TestReservations:
    def reserve(self, api, listing, start, end, message=""):
        return api.post(
            f"{LISTINGS}{listing}/reservations/",
            {"start_date": day(start), "end_date": day(end), "message": message},
            format="json",
        )

    def test_basic_flow(self, owner_api, renter_api, published_rental):
        created = self.reserve(renter_api, published_rental, 5, 7, "Pour un chantier")
        assert created.status_code == 201 and created.data["status"] == "PENDING"
        mine = renter_api.get(RESERVATIONS).data["results"]
        assert len(mine) == 1
        incoming = owner_api.get(RESERVATIONS, {"as": "owner"}).data["results"]
        assert len(incoming) == 1 and incoming[0]["renter_name"] == "Afi Locataire"
        accepted = owner_api.post(f"{RESERVATIONS}{created.data['id']}/accept/")
        assert accepted.status_code == 200 and accepted.data["status"] == "ACCEPTED"

    def test_rules(self, owner_api, renter_api, published_rental, published_sale, make_user):
        assert self.reserve(owner_api, published_rental, 5, 6).status_code == 403  # sa propre annonce
        assert self.reserve(renter_api, published_sale, 5, 6).status_code == 400  # une vente n'est pas réservable
        assert self.reserve(renter_api, published_rental, -3, 2).status_code == 400  # début passé
        assert self.reserve(renter_api, published_rental, 8, 5).status_code == 400  # fin avant début
        assert self.reserve(renter_api, published_rental, 5, 700).status_code == 400  # trop long
        assert self.reserve(as_user(make_user(phone_verified=False)), published_rental, 5, 6).status_code == 403

    def test_no_overlap_between_accepted_reservations(self, owner_api, renter_api, other_api, published_rental):
        first = self.reserve(renter_api, published_rental, 10, 14).data["id"]
        second = self.reserve(other_api, published_rental, 12, 16)
        assert second.status_code == 201  # deux demandes en attente peuvent se chevaucher
        assert owner_api.post(f"{RESERVATIONS}{first}/accept/").status_code == 200
        # la seconde ne peut plus être acceptée
        conflict = owner_api.post(f"{RESERVATIONS}{second.data['id']}/accept/")
        assert conflict.status_code == 409 and conflict.data["code"] == "dates_unavailable"
        # ni demandée sur des dates déjà prises
        taken = self.reserve(other_api, published_rental, 13, 13)
        assert taken.status_code == 409
        # des dates voisines restent possibles
        assert self.reserve(other_api, published_rental, 15, 16).status_code == 201
        booked = owner_api.get(f"{LISTINGS}{published_rental}/availability/").data["booked"]
        assert [{k: str(v) for k, v in b.items()} for b in booked] == [{"start_date": day(10), "end_date": day(14)}]

    def test_database_constraint_refuses_overlapping_accepted(self, owner_api, renter_api, other_api, published_rental):
        listing = Listing.objects.get(pk=published_rental)
        Reservation.objects.create(
            listing=listing, renter=renter_api.user, start_date=day(20), end_date=day(25), status="ACCEPTED"
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            Reservation.objects.create(
                listing=listing, renter=other_api.user, start_date=day(25), end_date=day(27), status="ACCEPTED"
            )
        # une réservation en attente ne déclenche pas la contrainte
        Reservation.objects.create(
            listing=listing, renter=other_api.user, start_date=day(22), end_date=day(23), status="PENDING"
        )

    def test_only_owner_decides_and_only_renter_cancels(self, owner_api, renter_api, other_api, published_rental):
        rid = self.reserve(renter_api, published_rental, 30, 31).data["id"]
        for api in (renter_api, other_api):
            assert api.post(f"{RESERVATIONS}{rid}/accept/").status_code == 404
            assert api.post(f"{RESERVATIONS}{rid}/decline/").status_code == 404
        assert owner_api.post(f"{RESERVATIONS}{rid}/cancel/").status_code == 404
        assert owner_api.post(f"{RESERVATIONS}{rid}/decline/").data["status"] == "DECLINED"
        assert owner_api.post(f"{RESERVATIONS}{rid}/decline/").status_code == 400  # déjà décidée
        rid2 = self.reserve(renter_api, published_rental, 30, 31).data["id"]
        assert renter_api.post(f"{RESERVATIONS}{rid2}/cancel/").data["status"] == "CANCELLED"

    def test_closing_declines_pending_requests(self, owner_api, renter_api, published_rental):
        rid = self.reserve(renter_api, published_rental, 40, 41).data["id"]
        owner_api.post(f"{LISTINGS}{published_rental}/close/")
        assert Reservation.objects.get(pk=rid).status == "DECLINED"
        assert self.reserve(renter_api, published_rental, 50, 51).status_code == 404

    def test_reservation_creates_notification(self, owner_api, renter_api, published_rental):
        from apps.notifications.models import Notification

        self.reserve(renter_api, published_rental, 60, 61)
        assert Notification.objects.filter(user=owner_api.user, type="MARKETPLACE").exists()


@pytest.mark.django_db
class TestContactAndModeration:
    def test_contact_starts_one_conversation_and_messages_work(self, owner_api, renter_api, published_sale):
        url = f"{LISTINGS}{published_sale}/contact/"
        first = renter_api.post(url)
        assert first.status_code == 201
        again = renter_api.post(url)
        assert again.status_code == 200 and again.data["conversation"] == first.data["conversation"]
        conversation = first.data["conversation"]
        sent = renter_api.post(
            f"/api/v1/conversations/{conversation}/messages/", {"body": "Toujours disponible ?"}, format="json"
        )
        assert sent.status_code == 201
        listing = owner_api.get("/api/v1/conversations/").data["results"][0]
        assert listing["request"]["kind"] == "listing" and listing["request"]["is_mine"] is True

    def test_cannot_contact_yourself_or_a_draft(self, owner_api, renter_api, published_sale, listing_payload):
        assert owner_api.post(f"{LISTINGS}{published_sale}/contact/").status_code == 403
        draft = owner_api.post(LISTINGS, listing_payload(), format="json").data["id"]
        assert renter_api.post(f"{LISTINGS}{draft}/contact/").status_code == 404

    def test_stranger_cannot_read_the_conversation(self, renter_api, other_api, published_sale):
        conversation = renter_api.post(f"{LISTINGS}{published_sale}/contact/").data["conversation"]
        assert other_api.get(f"/api/v1/conversations/{conversation}/").status_code == 404

    def test_admin_suspension_blocks_republication(self, plain_admin, owner_api, published_sale, api_client):
        url = f"/api/v1/admin/moderation/listing/{published_sale}/hide/"
        assert plain_admin.post(url, {}, format="json").status_code == 400  # motif obligatoire
        assert plain_admin.post(url, {"reason": "Annonce douteuse"}, format="json").status_code == 200
        assert api_client.get(LISTINGS).data["count"] == 0
        republish = owner_api.post(f"{LISTINGS}{published_sale}/publish/")
        assert republish.status_code == 403 and republish.data["code"] == "suspended_by_admin"
        assert AuditLog.objects.filter(action="listing.suspended_by_admin").exists()
        assert (
            plain_admin.post(
                f"/api/v1/admin/moderation/listing/{published_sale}/restore/", {}, format="json"
            ).status_code
            == 200
        )
        assert api_client.get(LISTINGS).data["count"] == 1

    def test_admin_marketplace_list_and_access(self, plain_admin, owner_api, published_sale):
        assert owner_api.get("/api/v1/admin/marketplace/").status_code == 403
        rows = plain_admin.get("/api/v1/admin/marketplace/").data["results"]
        assert rows[0]["detail_path"] == f"/marketplace/{published_sale}"
        done = plain_admin.post(f"/api/v1/admin/marketplace/{published_sale}/suspend/", {"reason": "x"}, format="json")
        assert done.status_code == 200 and done.data["status"] == "SUSPENDED"

    def test_users_can_report_a_listing(self, renter_api, owner_api, published_sale):
        payload = {"target_type": "listing", "target_id": published_sale, "category": "SCAM", "description": "Arnaque"}
        assert renter_api.post("/api/v1/reports/", payload, format="json").status_code == 201
        assert renter_api.post("/api/v1/reports/", payload, format="json").status_code == 409
        assert owner_api.post("/api/v1/reports/", payload, format="json").status_code == 400
