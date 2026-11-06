import pytest
from rest_framework.test import APIClient

from apps.accounts.models import SecurityLog
from conftest import DEFAULT_PASSWORD, login

pytestmark = pytest.mark.django_db
ME = "/api/v1/auth/me/"
CHANGE_PASSWORD = "/api/v1/auth/change-password/"
NEW_PASSWORD = "Nouveau-secret-2026"


# 8. Informations du compte
def test_me_returns_account_information_without_secrets(auth_client):
    response = auth_client.get(ME)
    assert response.status_code == 200
    data = response.data
    assert set(data) == {
        "id",
        "first_name",
        "last_name",
        "display_name",
        "phone_number",
        "email",
        "phone_verified",
        "email_verified",
        "preferred_language",
        "roles",
        "is_platform_admin",
        "date_joined",
    }
    assert data["roles"][0]["code"] == "CLIENT"
    assert data["is_platform_admin"] is False
    body = response.content.decode().lower()
    for secret in ("password", "token", "code_hash", "otp"):
        assert secret not in body


# 9. Modification des informations personnelles
def test_user_can_update_personal_information(auth_client):
    response = auth_client.patch(ME, {"first_name": "Afi", "email": "Afi@Example.tg"}, format="json")
    assert response.status_code == 200
    assert response.data["first_name"] == "Afi"
    assert response.data["email"] == "afi@example.tg"
    assert response.data["email_verified"] is False
    log = SecurityLog.objects.get(event="PROFILE_UPDATED")
    assert set(log.details["fields"]) == {"first_name", "email", "email_verified"}


def test_profile_update_cannot_change_roles_phone_or_privileges(auth_client):
    user = auth_client.user
    response = auth_client.patch(
        ME,
        {
            "roles": [{"code": "ADMIN"}],
            "phone_number": "+22899999999",
            "is_staff": True,
            "is_superuser": True,
            "phone_verified": False,
            "is_platform_admin": True,
        },
        format="json",
    )
    assert response.status_code == 200
    user.refresh_from_db()
    user.clear_role_cache()
    assert user.phone_number == "+22890000001"
    assert not user.is_staff and not user.is_superuser
    assert user.active_role_codes == {"CLIENT"}
    assert user.phone_verified is True


def test_profile_update_rejects_email_of_another_account(auth_client, make_user):
    make_user(email="pris@example.tg")
    response = auth_client.patch(ME, {"email": "PRIS@example.tg"}, format="json")
    assert response.status_code == 400
    assert "email" in response.data["fields"]


# 10. Changement de mot de passe
def test_change_password(user):
    current, other_device = APIClient(), APIClient()
    login(current, user.phone_number)
    login(other_device, user.phone_number)

    response = current.post(
        CHANGE_PASSWORD,
        {
            "current_password": DEFAULT_PASSWORD,
            "new_password": NEW_PASSWORD,
            "new_password_confirmation": NEW_PASSWORD,
        },
        format="json",
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)

    # La session courante continue avec le nouveau jeton, les autres appareils sont déconnectés.
    current.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    assert current.get(ME).status_code == 200
    assert other_device.get(ME).status_code == 401
    assert SecurityLog.objects.filter(user=user, event="PASSWORD_CHANGED").exists()


@pytest.mark.parametrize(
    ("data", "field"),
    [
        (
            {"current_password": "faux", "new_password": NEW_PASSWORD, "new_password_confirmation": NEW_PASSWORD},
            "current_password",
        ),
        (
            {"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD, "new_password_confirmation": "x"},
            "new_password_confirmation",
        ),
        (
            {"current_password": DEFAULT_PASSWORD, "new_password": "azerty", "new_password_confirmation": "azerty"},
            "new_password",
        ),
        (
            {
                "current_password": DEFAULT_PASSWORD,
                "new_password": DEFAULT_PASSWORD,
                "new_password_confirmation": DEFAULT_PASSWORD,
            },
            "new_password",
        ),
    ],
)
def test_change_password_validation(auth_client, data, field):
    response = auth_client.post(CHANGE_PASSWORD, data, format="json")
    assert response.status_code == 400
    assert field in response.data["fields"]
    auth_client.user.refresh_from_db()
    assert auth_client.user.check_password(DEFAULT_PASSWORD)
