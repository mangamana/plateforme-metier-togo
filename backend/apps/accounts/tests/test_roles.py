import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleRequest, SecurityLog
from conftest import login

pytestmark = pytest.mark.django_db
REQUESTS = "/api/v1/auth/role-requests/"


def assign_url(user):
    return f"/api/v1/auth/users/{user.id}/roles/"


def test_role_catalogue_is_public(api_client):
    response = api_client.get("/api/v1/auth/roles/")
    assert response.status_code == 200
    policies = {role["code"]: role["assignment_policy"] for role in response.data}
    assert len(policies) == 9
    assert policies["CLIENT"] == "SELF_SERVICE"
    assert policies["RECRUITER"] == "REQUIRES_APPROVAL"
    assert policies["ADMIN"] == policies["MODERATOR"] == policies["VERIFICATION_AGENT"] == "ADMIN_ONLY"


def test_my_roles(auth_client):
    response = auth_client.get("/api/v1/auth/my-roles/")
    assert [role["code"] for role in response.data] == ["CLIENT"]


# 15. Demande d'activation d'un rôle public
def test_self_service_role_is_activated_immediately_and_traced(auth_client):
    response = auth_client.post(REQUESTS, {"role": "PROFESSIONAL"}, format="json")
    assert response.status_code == 201
    assert response.data["status"] == "APPROVED" and response.data["auto_approved"] is True
    auth_client.user.clear_role_cache()
    assert auth_client.user.active_role_codes == {"CLIENT", "PROFESSIONAL"}
    assert SecurityLog.objects.filter(event="ROLE_GRANTED", details__role="PROFESSIONAL").exists()


def test_multiple_roles_can_be_combined(auth_client):
    for code in ("PROFESSIONAL", "TRAINER", "LEARNER"):
        assert auth_client.post(REQUESTS, {"role": code}, format="json").status_code == 201
    roles = [role["code"] for role in auth_client.get("/api/v1/auth/me/").data["roles"]]
    assert roles == ["CLIENT", "PROFESSIONAL", "TRAINER", "LEARNER"]


def test_role_requiring_approval_stays_pending(auth_client):
    response = auth_client.post(REQUESTS, {"role": "RECRUITER", "reason": "Entreprise de BTP à Lomé"}, format="json")
    assert response.status_code == 201
    assert response.data["status"] == "PENDING"
    auth_client.user.clear_role_cache()
    assert "RECRUITER" not in auth_client.user.active_role_codes


def test_duplicate_pending_request_is_rejected(auth_client):
    auth_client.post(REQUESTS, {"role": "TRAINING_CENTER"}, format="json")
    response = auth_client.post(REQUESTS, {"role": "TRAINING_CENTER"}, format="json")
    assert response.status_code == 409
    assert response.data["code"] == "role_request_pending"
    assert RoleRequest.objects.filter(status="PENDING").count() == 1


def test_role_already_held_is_rejected(auth_client):
    response = auth_client.post(REQUESTS, {"role": "CLIENT"}, format="json")
    assert response.status_code == 409
    assert response.data["code"] == "role_already_active"


def test_role_requiring_approval_needs_verified_phone(api_client, make_user):
    user = make_user(phone_verified=False)
    login(api_client, user.phone_number)
    response = api_client.post(REQUESTS, {"role": "RECRUITER"}, format="json")
    assert response.status_code == 403
    assert response.data["code"] == "phone_not_verified"


def test_inactive_role_cannot_be_requested(auth_client):
    Role.objects.filter(code="TRAINER").update(is_active=False)
    assert auth_client.post(REQUESTS, {"role": "TRAINER"}, format="json").status_code == 404


# 16. Un utilisateur ordinaire ne peut pas obtenir le rôle ADMIN
@pytest.mark.parametrize("code", ["ADMIN", "MODERATOR", "VERIFICATION_AGENT"])
def test_sensitive_roles_cannot_be_requested(auth_client, code):
    response = auth_client.post(REQUESTS, {"role": code}, format="json")
    assert response.status_code == 403
    assert response.data["code"] == "role_not_requestable"
    auth_client.user.clear_role_cache()
    assert code not in auth_client.user.active_role_codes
    assert not RoleRequest.objects.exists()
    assert SecurityLog.objects.filter(event="ROLE_REQUEST_DENIED").exists()


def test_ordinary_user_cannot_assign_admin_role_to_himself(auth_client):
    response = auth_client.post(assign_url(auth_client.user), {"role": "ADMIN"}, format="json")
    assert response.status_code == 403
    auth_client.user.clear_role_cache()
    assert "ADMIN" not in auth_client.user.active_role_codes
    assert SecurityLog.objects.filter(event="ACCESS_DENIED", user=auth_client.user).exists()


# 17. Endpoints réservés aux administrateurs
def test_admin_endpoints_are_forbidden_to_ordinary_users(auth_client, make_user):
    other = make_user()
    pending = RoleRequest.objects.create(user=other, requested_role=Role.objects.get(code="RECRUITER"))
    for method, url in [
        ("get", f"{REQUESTS}?scope=all"),
        ("post", f"{REQUESTS}{pending.id}/approve/"),
        ("post", f"{REQUESTS}{pending.id}/reject/"),
        ("get", assign_url(other)),
        ("post", assign_url(other)),
        ("delete", f"{assign_url(other)}CLIENT/"),
    ]:
        if method == "get":
            response = auth_client.get(url)  # des données passées à get() remplaceraient la chaîne de requête
        else:
            response = getattr(auth_client, method)(url, {"role": "MODERATOR", "review_note": "x"}, format="json")
        assert response.status_code == 403, (method, url, response.status_code)
    pending.refresh_from_db()
    assert pending.status == "PENDING"


def test_other_users_request_is_not_visible(auth_client, make_user):
    other = make_user()
    request = RoleRequest.objects.create(user=other, requested_role=Role.objects.get(code="RECRUITER"))
    assert auth_client.get(f"{REQUESTS}{request.id}/").status_code == 404
    assert auth_client.get(REQUESTS).data["count"] == 0


def test_admin_approves_pending_request(admin_client, make_user):
    candidate = make_user()
    client = APIClient()
    login(client, candidate.phone_number)
    request_id = client.post(REQUESTS, {"role": "RECRUITER"}, format="json").data["id"]

    listing = admin_client.get(f"{REQUESTS}?scope=all&status=PENDING")
    assert [item["id"] for item in listing.data["results"]] == [request_id]

    response = admin_client.post(f"{REQUESTS}{request_id}/approve/", {"review_note": "Pièces vérifiées"}, format="json")
    assert response.status_code == 200 and response.data["status"] == "APPROVED"
    candidate.clear_role_cache()
    assert "RECRUITER" in candidate.active_role_codes
    assert client.get("/api/v1/auth/me/").data["roles"][-1]["code"] == "RECRUITER"

    again = admin_client.post(f"{REQUESTS}{request_id}/approve/", {}, format="json")
    assert again.status_code == 409


def test_rejection_requires_a_reason(admin_client, make_user):
    candidate = make_user()
    request = RoleRequest.objects.create(user=candidate, requested_role=Role.objects.get(code="TRAINING_CENTER"))
    assert admin_client.post(f"{REQUESTS}{request.id}/reject/", {"review_note": ""}, format="json").status_code == 400
    response = admin_client.post(f"{REQUESTS}{request.id}/reject/", {"review_note": "Agrément manquant"}, format="json")
    assert response.data["status"] == "REJECTED" and response.data["review_note"] == "Agrément manquant"
    candidate.clear_role_cache()
    assert "TRAINING_CENTER" not in candidate.active_role_codes


def test_admin_can_assign_and_revoke_moderator(admin_client, make_user):
    target = make_user()
    assert admin_client.post(assign_url(target), {"role": "MODERATOR"}, format="json").status_code == 201
    target.clear_role_cache()
    assert target.has_role("MODERATOR")
    assert admin_client.delete(f"{assign_url(target)}MODERATOR/").status_code == 204
    target.clear_role_cache()
    assert not target.has_role("MODERATOR")
    events = list(SecurityLog.objects.filter(user=target).values_list("event", "actor"))
    assert ("ROLE_GRANTED", admin_client.user.id) in events
    assert ("ROLE_REVOKED", admin_client.user.id) in events


def test_only_superuser_can_grant_admin_role(admin_client, make_user):
    target = make_user()
    response = admin_client.post(assign_url(target), {"role": "ADMIN"}, format="json")
    assert response.status_code == 403
    target.clear_role_cache()
    assert not target.has_role("ADMIN")


def test_superuser_can_grant_admin_role(make_user):
    superuser = make_user(is_superuser=True, is_staff=True)
    client = APIClient()
    login(client, superuser.phone_number)
    target = make_user()
    assert client.post(assign_url(target), {"role": "ADMIN"}, format="json").status_code == 201
    target.clear_role_cache()
    assert target.is_platform_admin


def test_user_can_deactivate_self_service_role_but_not_client(auth_client):
    auth_client.post(REQUESTS, {"role": "LEARNER"}, format="json")
    assert auth_client.post("/api/v1/auth/my-roles/LEARNER/deactivate/").status_code == 204
    response = auth_client.post("/api/v1/auth/my-roles/CLIENT/deactivate/")
    assert response.status_code == 403
    assert response.data["code"] == "role_not_deactivatable"
    # Réactivation possible ensuite.
    assert auth_client.post(REQUESTS, {"role": "LEARNER"}, format="json").data["status"] == "APPROVED"


def test_revoked_role_disables_role_permission(make_user):
    from apps.accounts.permissions import IsProfessional

    user = make_user(roles=("PROFESSIONAL",))

    class FakeRequest:
        pass

    request = FakeRequest()
    request.user = user
    assert IsProfessional().has_permission(request, None)
    from apps.accounts.services.roles import revoke_role

    revoke_role(user, Role.objects.get(code="PROFESSIONAL"))
    assert not IsProfessional().has_permission(request, None)
