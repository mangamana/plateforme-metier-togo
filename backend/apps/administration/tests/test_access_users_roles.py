"""Accès au Super Dashboard, gestion des comptes et des rôles."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.administration.models import AuditLog
from conftest import DEFAULT_PASSWORD

from .conftest import ADMIN, as_user

READ_ENDPOINTS = [
    "dashboard/",
    "users/",
    "roles/",
    "verifications/",
    "organizations/",
    "moderation/",
    "reports/",
    "audit-logs/",
    "settings/",
    "trainings/",
    "jobs/",
    "missions/",
    "categories/categories/",
    "exports/registrations/",
]


@pytest.mark.django_db
class TestAccess:
    @pytest.mark.parametrize("path", READ_ENDPOINTS)
    def test_anonymous_is_refused(self, api_client, path):
        assert api_client.get(ADMIN + path).status_code == 401

    @pytest.mark.parametrize("path", READ_ENDPOINTS)
    def test_ordinary_user_and_professional_are_refused(self, member_api, pro_api, path):
        assert member_api.get(ADMIN + path).status_code == 403
        assert pro_api.get(ADMIN + path).status_code == 403

    @pytest.mark.parametrize("path", READ_ENDPOINTS)
    def test_superuser_can_read(self, super_api, path):
        assert super_api.get(ADMIN + path).status_code == 200

    def test_moderator_has_no_dashboard_access(self, moderator_api):
        assert moderator_api.get(ADMIN + "users/").status_code == 403


@pytest.mark.django_db
class TestUsers:
    def test_list_search_and_filters(self, plain_admin_api, make_user):
        make_user(first_name="Yawo", last_name="Agbeko", roles=("PROFESSIONAL",))
        response = plain_admin_api.get(ADMIN + "users/", {"q": "agbeko"})
        assert response.status_code == 200
        assert [r["last_name"] for r in response.data["results"]] == ["Agbeko"]
        assert plain_admin_api.get(ADMIN + "users/", {"role": "PROFESSIONAL"}).data["count"] >= 1

    def test_suspend_requires_reason_and_blocks_login(self, plain_admin_api, make_user):
        target = make_user()
        url = f"{ADMIN}users/{target.pk}/suspend/"
        assert plain_admin_api.post(url, {}, format="json").status_code == 400
        assert plain_admin_api.post(url, {"reason": "Fraude avérée"}, format="json").status_code == 200
        target.refresh_from_db()
        assert target.is_active is False
        assert AuditLog.objects.filter(action="user.suspended", target_id=str(target.pk)).exists()
        response = APIClient().post(
            "/api/v1/auth/login/", {"phone_number": target.phone_number, "password": DEFAULT_PASSWORD}, format="json"
        )
        assert response.status_code in (400, 401, 403)

    def test_reactivate(self, plain_admin_api, make_user):
        target = make_user()
        plain_admin_api.post(f"{ADMIN}users/{target.pk}/suspend/", {"reason": "Test"}, format="json")
        assert plain_admin_api.post(f"{ADMIN}users/{target.pk}/reactivate/", {}, format="json").status_code == 200
        target.refresh_from_db()
        assert target.is_active is True
        assert plain_admin_api.post(f"{ADMIN}users/{target.pk}/reactivate/", {}, format="json").status_code == 400

    def test_cannot_suspend_self_or_superuser_as_simple_admin(self, plain_admin_api, superuser):
        own = plain_admin_api.user
        r = plain_admin_api.post(f"{ADMIN}users/{own.pk}/suspend/", {"reason": "x"}, format="json")
        assert r.status_code == 403
        r = plain_admin_api.post(f"{ADMIN}users/{superuser.pk}/suspend/", {"reason": "x"}, format="json")
        assert r.status_code == 403
        superuser.refresh_from_db()
        assert superuser.is_active

    def test_last_active_superuser_is_protected(self, superuser):
        other = User.objects.create_superuser("+22890008888", password=DEFAULT_PASSWORD)
        api = as_user(other)
        assert api.post(f"{ADMIN}users/{superuser.pk}/suspend/", {"reason": "x"}, format="json").status_code == 200
        # `other` est le dernier super-administrateur actif : il ne peut pas se suspendre lui-même
        r = api.post(f"{ADMIN}users/{other.pk}/suspend/", {"reason": "x"}, format="json")
        assert r.status_code == 403
        assert User.objects.filter(is_superuser=True, is_active=True).count() == 1

    def test_limited_edit_never_changes_phone_or_password(self, plain_admin_api, make_user):
        target = make_user(first_name="Ancien")
        phone = target.phone_number
        r = plain_admin_api.patch(
            f"{ADMIN}users/{target.pk}/",
            {"first_name": "Nouveau", "phone_number": "+22890000000", "password": "x", "is_superuser": True},
            format="json",
        )
        assert r.status_code == 200
        target.refresh_from_db()
        assert (target.first_name, target.phone_number, target.is_superuser) == ("Nouveau", phone, False)
        assert target.check_password(DEFAULT_PASSWORD)
        assert AuditLog.objects.filter(action="user.updated").exists()


@pytest.mark.django_db
class TestRoles:
    def test_roles_catalogue(self, plain_admin_api):
        codes = [r["code"] for r in plain_admin_api.get(ADMIN + "roles/").data]
        assert "ADMIN" in codes and "PROFESSIONAL" in codes

    def test_assign_ordinary_role_needs_reason(self, plain_admin_api, make_user):
        target = make_user()
        url = f"{ADMIN}users/{target.pk}/roles/"
        assert plain_admin_api.post(url, {"role": "MODERATOR"}, format="json").status_code == 400
        assert plain_admin_api.post(url, {"role": "MODERATOR", "note": "Équipe"}, format="json").status_code == 200
        assert target.user_roles.filter(role__code="MODERATOR", status="ACTIVE").exists()
        assert AuditLog.objects.filter(action="role.assigned").exists()

    def test_admin_role_cannot_be_granted_by_simple_admin(self, plain_admin_api, make_user):
        target = make_user()
        r = plain_admin_api.post(
            f"{ADMIN}users/{target.pk}/roles/",
            {"role": "ADMIN", "note": "x", "password": DEFAULT_PASSWORD},
            format="json",
        )
        assert r.status_code == 403
        assert not target.user_roles.filter(role__code="ADMIN").exists()

    def test_admin_role_needs_password_confirmation(self, super_api, make_user):
        target = make_user()
        url = f"{ADMIN}users/{target.pk}/roles/"
        bad = super_api.post(url, {"role": "ADMIN", "note": "x", "password": "mauvais"}, format="json")
        assert bad.status_code == 403 and bad.data["code"] == "password_confirmation_failed"
        ok = super_api.post(
            url, {"role": "ADMIN", "note": "Nouvel administrateur", "password": DEFAULT_PASSWORD}, format="json"
        )
        assert ok.status_code == 200
        assert target.user_roles.filter(role__code="ADMIN", status="ACTIVE").exists()

    def test_no_self_assignment_of_admin_role(self, super_api, superuser):
        r = super_api.post(
            f"{ADMIN}users/{superuser.pk}/roles/",
            {"role": "ADMIN", "note": "x", "password": DEFAULT_PASSWORD},
            format="json",
        )
        assert r.status_code == 403 and r.data["code"] == "self_assignment"

    def test_revoke_role(self, plain_admin_api, make_user):
        target = make_user(roles=("MODERATOR",))
        r = plain_admin_api.post(
            f"{ADMIN}users/{target.pk}/roles/revoke/", {"role": "MODERATOR", "note": "Fin"}, format="json"
        )
        assert r.status_code == 200
        assert not target.user_roles.filter(role__code="MODERATOR", status="ACTIVE").exists()
