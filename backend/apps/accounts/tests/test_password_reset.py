import pytest
from rest_framework.test import APIClient

from apps.accounts.models import PhoneVerification
from conftest import last_sms_code, login

pytestmark = pytest.mark.django_db
REQUEST = "/api/v1/auth/password-reset/request/"
CONFIRM = "/api/v1/auth/password-reset/confirm/"
NEW_PASSWORD = "Nouveau-secret-2026"


def confirm_payload(phone, code, password=NEW_PASSWORD):
    return {"phone_number": phone, "code": code, "new_password": password, "new_password_confirmation": password}


def test_request_does_not_reveal_whether_account_exists(api_client, user, sms_outbox):
    existing = api_client.post(REQUEST, {"phone_number": user.phone_number}, format="json")
    unknown = api_client.post(REQUEST, {"phone_number": "+22899887766"}, format="json")

    assert existing.status_code == unknown.status_code == 200
    # Mêmes champs et mêmes valeurs (hors numéro masqué) : rien ne distingue les deux cas.
    assert set(existing.data) == set(unknown.data)
    for key in ("detail", "expires_in", "resend_available_in", "delivery"):
        assert existing.data[key] == unknown.data[key]
    # Un seul SMS envoyé : au titulaire du compte existant.
    assert [m.to for m in sms_outbox] == [user.phone_number]


def test_full_password_reset_flow(api_client, make_user):
    user = make_user(phone_verified=False)
    other_session = APIClient()
    login(other_session, user.phone_number)

    api_client.post(REQUEST, {"phone_number": user.phone_number}, format="json")
    response = api_client.post(CONFIRM, confirm_payload(user.phone_number, last_sms_code()), format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert user.phone_verified  # la réception du SMS prouve la possession du numéro
    assert other_session.get("/api/v1/auth/me/").status_code == 401  # sessions existantes révoquées
    assert PhoneVerification.objects.get().verified_at is not None


def test_reset_with_wrong_code_fails(api_client, user):
    api_client.post(REQUEST, {"phone_number": user.phone_number}, format="json")
    wrong = "000000" if last_sms_code() != "000000" else "111111"
    response = api_client.post(CONFIRM, confirm_payload(user.phone_number, wrong), format="json")
    assert response.status_code == 400
    assert response.data["code"] == "otp_invalid"
    user.refresh_from_db()
    assert not user.check_password(NEW_PASSWORD)


def test_reset_for_unknown_number_gives_generic_error(api_client):
    response = api_client.post(CONFIRM, confirm_payload("+22899887766", "123456"), format="json")
    assert response.status_code == 400
    assert response.data["code"] == "otp_invalid"


def test_weak_password_rejected_identically_for_known_and_unknown_numbers(api_client, user):
    known = api_client.post(CONFIRM, confirm_payload(user.phone_number, "123456", "azerty"), format="json")
    unknown = api_client.post(CONFIRM, confirm_payload("+22899887766", "123456", "azerty"), format="json")
    assert known.status_code == unknown.status_code == 400
    assert known.data == unknown.data
