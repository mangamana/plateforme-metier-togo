import pytest
from rest_framework.test import APIClient

from apps.administration.models import AuditLog
from apps.organizations import services
from apps.organizations.models import OrganizationProfile
from conftest import login

pytestmark = pytest.mark.django_db
PAYLOAD = {
    "organization_name": "Atelier Dzidzo",
    "organization_type": "WORKSHOP",
    "description": "Atelier de couture à Lomé.",
    "phone_number": "90 55 44 33",
    "email": "contact@dzidzo.tg",
}


def client_for(make_user, **kwargs):
    client = APIClient()
    user = make_user(**kwargs)
    login(client, user.phone_number)
    client.user = user
    return client


# 21. Gestion des organisations
def test_create_get_update_organization(pro_client, image_upload):
    response = pro_client.post("/api/v1/organizations/", PAYLOAD, format="json")
    assert response.status_code == 201, response.content
    assert response.data["slug"] == "atelier-dzidzo"
    assert response.data["phone_number"] == "+22890554433"
    assert response.data["verification_status"] == "UNVERIFIED"

    response = pro_client.patch(
        "/api/v1/organizations/me/",
        {"description": "Couture et broderie.", "verification_status": "VERIFIED"},
        format="json",
    )
    assert response.data["description"] == "Couture et broderie."
    assert response.data["verification_status"] == "UNVERIFIED"  # jamais modifiable par le propriétaire

    response = pro_client.post(
        "/api/v1/organizations/me/images/", {"kind": "logo", "file": image_upload()}, format="multipart"
    )
    assert response.status_code == 200 and response.data["logo_url"].endswith(".webp")
    assert pro_client.get("/api/v1/organizations/me/").data["organization_name"] == "Atelier Dzidzo"
    assert pro_client.post("/api/v1/organizations/", PAYLOAD, format="json").status_code == 409


def test_organization_requires_suitable_role_and_verified_phone(make_user):
    client_only = client_for(make_user)
    assert client_only.post("/api/v1/organizations/", PAYLOAD, format="json").status_code == 403

    unverified = client_for(make_user, roles=("PROFESSIONAL",), phone_verified=False)
    response = unverified.post("/api/v1/organizations/", PAYLOAD, format="json")
    assert response.status_code == 403 and response.data["code"] == "phone_not_verified"

    professional = client_for(make_user, roles=("PROFESSIONAL",))
    center = {**PAYLOAD, "organization_type": "TRAINING_CENTER"}
    assert professional.post("/api/v1/organizations/", center, format="json").status_code == 403

    training_center = client_for(make_user, roles=("TRAINING_CENTER",))
    assert training_center.post("/api/v1/organizations/", center, format="json").status_code == 201


def test_organization_is_private_to_its_owner(pro_client, make_user):
    pro_client.post("/api/v1/organizations/", PAYLOAD, format="json")
    other = client_for(make_user, roles=("RECRUITER",))
    assert other.get("/api/v1/organizations/me/").status_code == 404
    assert other.patch("/api/v1/organizations/me/", {"description": "x"}, format="json").status_code == 404
    assert OrganizationProfile.objects.get().description == PAYLOAD["description"]


def test_verification_status_change_is_audited(pro_client, make_user):
    pro_client.post("/api/v1/organizations/", PAYLOAD, format="json")
    admin = make_user(is_superuser=True, is_staff=True)
    organization = OrganizationProfile.objects.get()
    services.set_verification_status(organization, "VERIFIED", admin)
    log = AuditLog.objects.get(action="organization.verification_status")
    assert log.actor == admin and log.details == {"previous": "UNVERIFIED", "new": "VERIFIED"}
