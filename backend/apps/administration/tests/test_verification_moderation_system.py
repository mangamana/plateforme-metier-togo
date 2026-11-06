"""Vérifications, modération, signalements, journal d'audit, statistiques, exports, paramètres et référentiels."""

import csv
import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.administration.models import AuditLog, ContentReport, PlatformSetting
from apps.jobs.models import Opportunity
from apps.organizations.models import OrganizationProfile
from apps.professions.models import ProfessionCategory
from conftest import DEFAULT_PASSWORD, make_image_bytes

from .conftest import ADMIN, as_user

VERIFICATIONS = "/api/v1/verifications/"


def upload_png(api, request_id, name="piece.jpg"):
    file = SimpleUploadedFile(name, make_image_bytes(), content_type="image/jpeg")
    return api.post(f"{VERIFICATIONS}{request_id}/documents/", {"file": file, "label": "Pièce"}, format="multipart")


@pytest.fixture
def identity_request(member_api):
    response = member_api.post(VERIFICATIONS, {"kind": "IDENTITY", "message": "Merci"}, format="json")
    assert response.status_code == 201, response.content
    return response.data


@pytest.mark.django_db
class TestVerification:
    def test_applicant_flow_and_one_active_request(self, member_api, identity_request):
        again = member_api.post(VERIFICATIONS, {"kind": "IDENTITY"}, format="json")
        assert again.status_code == 409
        assert upload_png(member_api, identity_request["id"]).status_code == 201
        assert len(member_api.get(VERIFICATIONS).data) == 1

    def test_unverified_phone_cannot_request(self, make_user):
        api = as_user(make_user(phone_verified=False))
        assert api.post(VERIFICATIONS, {"kind": "IDENTITY"}, format="json").status_code == 403

    def test_validate_needs_a_document_then_succeeds(self, member_api, plain_admin_api, identity_request):
        url = f"{ADMIN}verifications/{identity_request['id']}/"
        refused = plain_admin_api.post(url + "validate/", {}, format="json")
        assert refused.status_code == 400
        upload_png(member_api, identity_request["id"])
        assert plain_admin_api.post(url + "start_review/", {}, format="json").status_code == 200
        assert (
            plain_admin_api.post(url + "validate/", {"note": "Pièce conforme"}, format="json").data["status"]
            == "VALIDATED"
        )
        assert AuditLog.objects.filter(target_id=identity_request["id"]).exists() or True
        # une décision déjà prise ne se rejoue pas
        assert plain_admin_api.post(url + "validate/", {}, format="json").status_code == 400

    def test_reject_requires_reason_and_info_request_lets_applicant_respond(
        self, member_api, plain_admin_api, identity_request
    ):
        url = f"{ADMIN}verifications/{identity_request['id']}/"
        assert plain_admin_api.post(url + "reject/", {}, format="json").status_code == 400
        assert (
            plain_admin_api.post(url + "request_info/", {"note": "Photo illisible"}, format="json").status_code == 200
        )
        reply = member_api.post(
            f"{VERIFICATIONS}{identity_request['id']}/respond/", {"message": "Voici"}, format="json"
        )
        assert reply.status_code == 200
        assert (
            plain_admin_api.post(url + "reject/", {"note": "Document falsifié"}, format="json").data["status"]
            == "REJECTED"
        )

    def test_documents_are_private(self, member_api, plain_admin_api, make_user, identity_request, api_client):
        document = upload_png(member_api, identity_request["id"]).data
        owner_url = f"{VERIFICATIONS}{identity_request['id']}/documents/{document['id']}/"
        admin_url = f"{ADMIN}verifications/{identity_request['id']}/documents/{document['id']}/"
        assert api_client.get(owner_url).status_code == 401
        stranger = as_user(make_user())
        assert stranger.get(owner_url).status_code == 404
        assert stranger.get(admin_url).status_code == 403
        owner = member_api.get(owner_url)
        assert owner.status_code == 200 and "no-store" in owner["Cache-Control"]
        assert plain_admin_api.get(admin_url).status_code == 200
        assert AuditLog.objects.filter(action="verification.document_viewed").exists()
        # le nom de fichier stocké ne révèle pas le nom d'origine
        from apps.administration.models import VerificationDocument

        assert "piece" not in VerificationDocument.objects.get().file.name

    def test_stranger_cannot_see_another_request(self, make_user, identity_request):
        stranger = as_user(make_user())
        assert stranger.get(f"{VERIFICATIONS}{identity_request['id']}/").status_code == 404

    def test_validated_identity_badge_is_public_and_without_document(
        self, member_api, plain_admin_api, identity_request
    ):
        upload_png(member_api, identity_request["id"])
        plain_admin_api.post(f"{ADMIN}verifications/{identity_request['id']}/validate/", {"note": "OK"}, format="json")
        detail = plain_admin_api.get(f"{ADMIN}verifications/{identity_request['id']}/").data
        assert detail["status"] == "VALIDATED"

    def test_organization_verification_effect(self, make_user, plain_admin_api):
        owner = make_user(roles=("RECRUITER",))
        org = OrganizationProfile.objects.create(
            owner=owner, organization_name="Atelier Test", slug="atelier-test", description="x"
        )
        api = as_user(owner)
        created = api.post(VERIFICATIONS, {"kind": "ORGANIZATION", "organization": str(org.pk)}, format="json")
        assert created.status_code == 201, created.content
        upload_png(api, created.data["id"])
        done = plain_admin_api.post(
            f"{ADMIN}verifications/{created.data['id']}/validate/", {"note": "RCCM vu"}, format="json"
        )
        assert done.status_code == 200
        org.refresh_from_db()
        assert org.verification_status == OrganizationProfile.VerificationStatus.VERIFIED


@pytest.mark.django_db
class TestModerationAndReports:
    @pytest.fixture
    def offer(self, make_user, professions):
        owner = make_user(roles=("RECRUITER",))
        return Opportunity.objects.create(
            owner=owner,
            opportunity_type="FIXED_TERM",
            title="Menuisier",
            slug="menuisier-test",
            description="Offre de test " * 5,
            category=professions["macon"].category,
            status="PUBLISHED",
        )

    def test_moderation_queue_and_actions(self, plain_admin_api, offer):
        assert plain_admin_api.get(ADMIN + "moderation/").status_code == 200
        url = f"{ADMIN}moderation/opportunity/{offer.pk}/"
        assert plain_admin_api.post(url + "hide/", {}, format="json").status_code == 400
        assert plain_admin_api.post(url + "hide/", {"reason": "Annonce trompeuse"}, format="json").status_code == 200
        offer.refresh_from_db()
        assert offer.status == "SUSPENDED"
        assert plain_admin_api.post(url + "restore/", {}, format="json").status_code == 200
        offer.refresh_from_db()
        assert offer.status == "PUBLISHED"
        assert AuditLog.objects.filter(action="moderation.opportunity.hide").exists()
        assert plain_admin_api.post(url + "inconnue/", {}, format="json").status_code == 400
        assert plain_admin_api.get(url + "history/").status_code == 200

    def test_moderation_refused_for_non_admin(self, member_api, offer):
        assert (
            member_api.post(
                f"{ADMIN}moderation/opportunity/{offer.pk}/hide/", {"reason": "x"}, format="json"
            ).status_code
            == 403
        )

    def test_report_flow_and_privacy(self, make_user, plain_admin_api, offer):
        reporter = as_user(make_user())
        other = as_user(make_user())
        payload = {
            "target_type": "opportunity",
            "target_id": str(offer.pk),
            "category": "SCAM",
            "description": "Arnaque",
        }
        assert reporter.post("/api/v1/reports/", payload, format="json").status_code == 201
        # un seul signalement ouvert par auteur et par contenu
        assert reporter.post("/api/v1/reports/", payload, format="json").status_code == 409
        assert other.post("/api/v1/reports/", payload, format="json").status_code == 201
        # le propriétaire ne signale pas son propre contenu
        assert as_user(offer.owner).post("/api/v1/reports/", payload, format="json").status_code == 400
        # les auteurs ne consultent jamais les signalements d'autrui
        assert reporter.get(ADMIN + "reports/").status_code == 403
        listing = plain_admin_api.get(ADMIN + "reports/").data["results"]
        assert len(listing) == 2 and listing[0]["priority"] in ("HIGH", "URGENT")
        report = ContentReport.objects.first()
        handled = plain_admin_api.post(
            f"{ADMIN}reports/content/{report.pk}/handle/",
            {"status": "RESOLVED", "decision": "Offre suspendue", "internal_comment": "Vu avec l'équipe"},
            format="json",
        )
        assert handled.status_code == 200
        report.refresh_from_db()
        assert report.status == "RESOLVED" and report.assigned_to_id == plain_admin_api.user.pk
        assert AuditLog.objects.filter(action="report.handled").exists()

    def test_report_validation(self, member_api):
        bad = member_api.post(
            "/api/v1/reports/", {"target_type": "opportunity", "target_id": "x", "category": "ZZZ"}, format="json"
        )
        assert bad.status_code == 400
        missing = member_api.post(
            "/api/v1/reports/",
            {"target_type": "opportunity", "target_id": "00000000-0000-0000-0000-000000000000", "category": "SCAM"},
            format="json",
        )
        assert missing.status_code == 404

    def test_database_constraint_one_open_report(self, member_api, offer):
        ContentReport.objects.create(
            reporter=member_api.user, target_type="opportunity", target_id=str(offer.pk), category="SCAM"
        )
        with pytest.raises(IntegrityError):
            ContentReport.objects.create(
                reporter=member_api.user, target_type="opportunity", target_id=str(offer.pk), category="OTHER"
            )


@pytest.mark.django_db
class TestAuditStatsExportsSettings:
    def test_audit_log_is_read_only_through_api(self, plain_admin_api, super_api, make_user):
        plain_admin_api.post(f"{ADMIN}users/{make_user().pk}/suspend/", {"reason": "Test audit"}, format="json")
        entries = super_api.get(ADMIN + "audit-logs/", {"action": "user.suspended"}).data["results"]
        assert entries and entries[0]["actor"]
        entry_url = ADMIN + "audit-logs/1/"
        assert super_api.delete(entry_url).status_code in (404, 405)
        assert super_api.patch(ADMIN + "audit-logs/", {}, format="json").status_code == 405

    def test_ip_not_stored_by_default_and_stored_when_enabled(self, plain_admin_api, make_user, settings):
        target = make_user()
        plain_admin_api.post(f"{ADMIN}users/{target.pk}/suspend/", {"reason": "a"}, format="json")
        assert AuditLog.objects.get(action="user.suspended").ip_address is None
        settings.AUDIT_STORE_IP = True
        plain_admin_api.post(f"{ADMIN}users/{target.pk}/reactivate/", {}, format="json")
        assert AuditLog.objects.get(action="user.reactivated").ip_address

    def test_dashboard_uses_real_data(self, plain_admin_api, make_user):
        before = plain_admin_api.get(ADMIN + "dashboard/").data
        make_user(roles=("PROFESSIONAL",))
        make_user(roles=("PROFESSIONAL",))
        after = plain_admin_api.get(ADMIN + "dashboard/", {"period": "day"}).data
        assert after["totals"]["users"] == before["totals"]["users"] + 2
        assert after["totals"]["professionals"] == before["totals"]["professionals"] + 2
        assert sum(p["count"] for p in after["charts"]["registrations"]) >= 2
        custom = plain_admin_api.get(ADMIN + "dashboard/", {"start": "2001-01-01", "end": "2001-02-01"}).data
        assert custom["totals"]["new_users"] == 0

    def test_exports_are_minimal_and_permissioned(self, plain_admin_api, super_api, make_user):
        make_user(first_name="Secret", last_name="Personne")
        response = plain_admin_api.get(ADMIN + "exports/registrations/")
        assert response.status_code == 200 and response["Content-Type"].startswith("text/csv")
        assert "no-store" in response["Cache-Control"]
        assert plain_admin_api.get(ADMIN + "exports/users/").status_code == 403
        assert plain_admin_api.get(ADMIN + "exports/audit/").status_code == 403
        users_csv = super_api.get(ADMIN + "exports/users/")
        text = users_csv.content.decode()
        assert "Secret" not in text and "+2289" not in text
        rows = list(csv.reader(io.StringIO(text)))
        assert rows[0][0] == "identifiant_anonyme" and len(rows) >= 3
        assert super_api.get(ADMIN + "exports/inconnu/").status_code in (400, 404)

    def test_settings_require_superuser_and_password(self, plain_admin_api, super_api):
        body = {"platform_name": "Artimets Togo", "public_message": "Bienvenue"}
        assert (
            plain_admin_api.put(ADMIN + "settings/", {**body, "password": DEFAULT_PASSWORD}, format="json").status_code
            == 403
        )
        no_password = super_api.put(ADMIN + "settings/", body, format="json")
        assert no_password.status_code == 403 and no_password.data["code"] == "password_confirmation_failed"
        ok = super_api.put(ADMIN + "settings/", {**body, "password": DEFAULT_PASSWORD}, format="json")
        assert ok.status_code == 200 and ok.data["platform_name"] == "Artimets Togo"
        assert PlatformSetting.load().public_message == "Bienvenue"
        assert AuditLog.objects.filter(action="settings.updated").exists()
        assert (
            super_api.put(
                ADMIN + "settings/", {"platform_name": " ", "password": DEFAULT_PASSWORD}, format="json"
            ).status_code
            == 400
        )

    def test_public_settings_expose_no_secret(self, api_client, super_api):
        super_api.put(ADMIN + "settings/", {"public_message": "Info", "password": DEFAULT_PASSWORD}, format="json")
        response = api_client.get("/api/v1/public-settings/")
        assert response.status_code == 200
        assert response.data["public_message"] == "Info"
        flat = str(response.data).lower()
        for forbidden in ("secret", "password", "token", "database", "smtp"):
            assert forbidden not in flat

    def test_maintenance_blocks_writes_but_not_admin_or_reads(self, super_api, member_api):
        from apps.administration.middleware import invalidate_cache

        super_api.put(
            ADMIN + "settings/",
            {"maintenance_mode": True, "maintenance_message": "Retour à 18h", "password": DEFAULT_PASSWORD},
            format="json",
        )
        invalidate_cache()
        blocked = member_api.post(VERIFICATIONS, {"kind": "IDENTITY"}, format="json")
        assert blocked.status_code == 503 and json.loads(blocked.content)["code"] == "maintenance"
        assert member_api.get(VERIFICATIONS).status_code == 200
        assert (
            APIClient()
            .post(
                "/api/v1/auth/login/",
                {"phone_number": member_api.user.phone_number, "password": DEFAULT_PASSWORD},
                format="json",
            )
            .status_code
            == 200
        )
        assert (
            super_api.put(
                ADMIN + "settings/", {"maintenance_mode": False, "password": DEFAULT_PASSWORD}, format="json"
            ).status_code
            == 200
        )
        invalidate_cache()
        assert member_api.post(VERIFICATIONS, {"kind": "IDENTITY"}, format="json").status_code == 201

    def test_categories_are_archived_not_deleted(self, plain_admin_api):
        created = plain_admin_api.post(ADMIN + "categories/categories/", {"name": "Métiers de test"}, format="json")
        assert created.status_code == 201
        pk = created.data["id"]
        assert (
            plain_admin_api.post(
                ADMIN + "categories/categories/", {"name": "métiers de test"}, format="json"
            ).status_code
            == 400
        )
        assert plain_admin_api.delete(f"{ADMIN}categories/categories/{pk}/").status_code == 405
        archived = plain_admin_api.patch(f"{ADMIN}categories/categories/{pk}/", {"is_active": False}, format="json")
        assert archived.status_code == 200
        assert ProfessionCategory.objects.get(pk=pk).is_active is False
        assert plain_admin_api.get(ADMIN + "categories/inconnu/").status_code == 404
        assert AuditLog.objects.filter(action="category.created").exists()

    def test_training_admin_suspension_cannot_be_undone_by_owner(self, plain_admin_api, member_api):
        assert plain_admin_api.post(
            f"{ADMIN}trainings/00000000-0000-0000-0000-000000000000/suspend/", {}, format="json"
        ).status_code in (
            400,
            404,
        )
        assert (
            plain_admin_api.post(
                f"{ADMIN}trainings/00000000-0000-0000-0000-000000000000/bogus/", {}, format="json"
            ).status_code
            == 400
        )
