import pytest

from apps.accounts.models import SecurityLog, User
from conftest import DEFAULT_PASSWORD, last_sms_code

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/register/"


def payload(**overrides):
    data = {
        "first_name": "Kossi",
        "last_name": "Agbeko",
        "phone_number": "91 23 45 67",
        "email": "",
        "password": DEFAULT_PASSWORD,
        "password_confirmation": DEFAULT_PASSWORD,
        "accept_terms": True,
    }
    data.update(overrides)
    return data


# 1. Inscription valide
def test_valid_registration_creates_client_account_and_sends_otp(api_client, sms_outbox):
    response = api_client.post(URL, payload(), format="json")

    assert response.status_code == 201, response.content
    user = User.objects.get(phone_number="+22891234567")
    assert user.first_name == "Kossi" and user.last_name == "Agbeko"
    assert user.check_password(DEFAULT_PASSWORD)
    assert DEFAULT_PASSWORD not in user.password
    assert user.email is None
    assert not user.phone_verified

    # Seul le rôle public initial CLIENT est attribué.
    assert [role["code"] for role in response.data["user"]["roles"]] == ["CLIENT"]
    assert user.active_role_codes == {"CLIENT"}
    assert not user.is_staff and not user.is_superuser

    # Session ouverte : access dans le corps, refresh dans un cookie httpOnly.
    assert response.data["access"]
    cookie = response.cookies["pmt_refresh"]
    assert cookie["httponly"] and cookie["path"] == "/api/v1/auth/"
    assert "refresh" not in response.data

    # Vérification téléphonique déclenchée, sans exposer le code (OTP_DEV_EXPOSE_CODE=False en test).
    assert response.data["otp"]["delivery"] == "simulated"
    assert "dev_code" not in response.data["otp"]
    assert len(sms_outbox) == 1 and sms_outbox[0].to == "+22891234567"
    assert last_sms_code() not in response.content.decode()
    assert SecurityLog.objects.filter(user=user, event="REGISTERED").exists()


def test_registration_cannot_grant_privileged_roles(api_client):
    response = api_client.post(URL, payload(roles=["ADMIN"], is_staff=True, is_superuser=True), format="json")
    assert response.status_code == 201
    user = User.objects.get(phone_number="+22891234567")
    assert user.active_role_codes == {"CLIENT"}
    assert not user.is_staff and not user.is_superuser


# 2. Numéro déjà utilisé (y compris saisi sous une autre forme)
def test_registration_with_existing_phone_number_is_rejected(api_client, make_user):
    make_user(phone_number="+22891234567")
    response = api_client.post(URL, payload(phone_number="+228 91 23 45 67"), format="json")
    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert "phone_number" in response.data["fields"]
    assert User.objects.filter(phone_number="+22891234567").count() == 1


# 3. Données invalides
@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"phone_number": "12345"}, "phone_number"),
        ({"phone_number": "+22812345678"}, "phone_number"),  # préfixe togolais inexistant
        ({"first_name": ""}, "first_name"),
        ({"email": "pas-un-email"}, "email"),
        ({"password_confirmation": "Autre-mot-de-passe-1"}, "password_confirmation"),
        ({"accept_terms": False}, "accept_terms"),
        ({"password": "12345678", "password_confirmation": "12345678"}, "password"),  # trop simple
        ({"password": "court", "password_confirmation": "court"}, "password"),
    ],
)
def test_registration_with_invalid_data_is_rejected(api_client, overrides, field):
    response = api_client.post(URL, payload(**overrides), format="json")
    assert response.status_code == 400, response.content
    assert field in response.data["fields"]
    assert not User.objects.exists()


def test_registration_rejects_duplicate_email_case_insensitively(api_client, make_user):
    make_user(email="kossi@example.tg")
    response = api_client.post(URL, payload(email="KOSSI@example.tg"), format="json")
    assert response.status_code == 400
    assert "email" in response.data["fields"]


def test_registration_stores_email_in_lowercase(api_client):
    api_client.post(URL, payload(email="Kossi.Agbeko@Example.TG"), format="json")
    assert User.objects.get().email == "kossi.agbeko@example.tg"


def test_registration_succeeds_even_if_sms_is_unavailable(api_client, settings):
    settings.SMS_BACKEND = "apps.core.sms.DisabledSmsBackend"
    response = api_client.post(URL, payload(), format="json")
    assert response.status_code == 201
    assert response.data["otp"] is None
    assert User.objects.filter(phone_number="+22891234567").exists()
