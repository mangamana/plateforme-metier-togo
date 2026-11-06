from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import PhoneVerification, SecurityLog
from conftest import last_sms_code, login

pytestmark = pytest.mark.django_db
SEND = "/api/v1/auth/phone/send-otp/"
RESEND = "/api/v1/auth/phone/resend-otp/"
VERIFY = "/api/v1/auth/phone/verify-otp/"
STATUS = "/api/v1/auth/phone/status/"


@pytest.fixture
def unverified_client(api_client, make_user):
    user = make_user(phone_verified=False)
    login(api_client, user.phone_number)
    api_client.user = user
    return api_client


def age_last_code(seconds: int):
    PhoneVerification.objects.update(created_at=timezone.now() - timedelta(seconds=seconds))


# 11. Demande de vérification
def test_send_otp(unverified_client, sms_outbox):
    response = unverified_client.post(SEND)
    assert response.status_code == 200
    assert response.data["delivery"] == "simulated"
    assert response.data["phone_number_masked"] == "+228••••0001"
    assert response.data["expires_in"] == 300
    assert "dev_code" not in response.data
    assert len(sms_outbox) == 1

    verification = PhoneVerification.objects.get()
    code = last_sms_code()
    # Le code n'est stocké qu'haché.
    assert code not in verification.code_hash and len(verification.code_hash) == 64
    assert SecurityLog.objects.filter(event="OTP_SENT").exists()
    assert code not in str(list(SecurityLog.objects.values_list("details", flat=True)))


def test_dev_code_exposed_only_when_enabled_with_simulated_backend(unverified_client, settings):
    settings.OTP_DEV_EXPOSE_CODE = True
    response = unverified_client.post(SEND)
    assert response.data["dev_code"] == last_sms_code()


def test_send_otp_requires_authentication(api_client):
    assert api_client.post(SEND).status_code == 401


# 12. Code valide
def test_valid_otp_verifies_phone(unverified_client):
    unverified_client.post(SEND)
    response = unverified_client.post(VERIFY, {"code": last_sms_code()}, format="json")
    assert response.status_code == 200
    assert response.data["phone_verified"] is True
    unverified_client.user.refresh_from_db()
    assert unverified_client.user.phone_verified and unverified_client.user.phone_verified_at
    assert PhoneVerification.objects.get().verified_at is not None

    # Un code ne peut servir qu'une fois.
    unverified_client.user.phone_verified = False
    unverified_client.user.save()
    response = unverified_client.post(VERIFY, {"code": last_sms_code()}, format="json")
    assert response.data["code"] == "otp_not_found"


def test_wrong_otp_reports_remaining_attempts(unverified_client):
    unverified_client.post(SEND)
    wrong = "000000" if last_sms_code() != "000000" else "111111"
    response = unverified_client.post(VERIFY, {"code": wrong}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "otp_invalid"
    assert "4 tentatives" in response.data["message"]
    assert PhoneVerification.objects.get().attempts == 1


def test_otp_must_have_six_digits(unverified_client):
    response = unverified_client.post(VERIFY, {"code": "12ab"}, format="json")
    assert response.status_code == 400
    assert "code" in response.data["fields"]


# 13. Code expiré
def test_expired_otp_is_rejected(unverified_client):
    unverified_client.post(SEND)
    PhoneVerification.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    response = unverified_client.post(VERIFY, {"code": last_sms_code()}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "otp_expired"
    unverified_client.user.refresh_from_db()
    assert not unverified_client.user.phone_verified


# 14. Dépassement du nombre de tentatives
def test_too_many_attempts_invalidate_the_code(unverified_client, settings):
    settings.OTP_MAX_ATTEMPTS = 3
    unverified_client.post(SEND)
    good = last_sms_code()
    wrong = "000000" if good != "000000" else "111111"

    for _ in range(2):
        assert unverified_client.post(VERIFY, {"code": wrong}, format="json").data["code"] == "otp_invalid"
    assert unverified_client.post(VERIFY, {"code": wrong}, format="json").data["code"] == "otp_attempts_exceeded"

    # Même le bon code est désormais refusé.
    response = unverified_client.post(VERIFY, {"code": good}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "otp_not_found"
    assert PhoneVerification.objects.get().invalidated_at is not None


def test_resend_is_limited_by_cooldown(unverified_client):
    unverified_client.post(SEND)
    response = unverified_client.post(RESEND)
    assert response.status_code == 429
    assert response.data["code"] == "otp_rate_limited"
    assert 0 < int(response["Retry-After"]) <= 60


def test_new_code_invalidates_previous_one(unverified_client):
    unverified_client.post(SEND)
    first = last_sms_code()
    age_last_code(61)
    assert unverified_client.post(RESEND).status_code == 200
    second = last_sms_code()

    if first != second:
        assert unverified_client.post(VERIFY, {"code": first}, format="json").status_code == 400
    assert unverified_client.post(VERIFY, {"code": second}, format="json").status_code == 200
    assert PhoneVerification.objects.filter(invalidated_at__isnull=False).count() == 1


def test_hourly_send_quota(unverified_client, settings):
    settings.OTP_MAX_SENDS_PER_HOUR = 2
    for _ in range(2):
        assert unverified_client.post(SEND).status_code == 200
        age_last_code(61)
    response = unverified_client.post(SEND)
    assert response.status_code == 429
    assert "Nombre maximal" in response.data["message"]


def test_resend_without_previous_code_is_rejected(unverified_client):
    response = unverified_client.post(RESEND)
    assert response.status_code == 400
    assert response.data["code"] == "otp_not_found"


def test_already_verified_phone_cannot_request_code(auth_client):
    response = auth_client.post(SEND)
    assert response.status_code == 400


def test_sms_provider_unavailable_returns_503(unverified_client, settings):
    settings.SMS_BACKEND = "apps.core.sms.DisabledSmsBackend"
    response = unverified_client.post(SEND)
    assert response.status_code == 503
    assert response.data["code"] == "sms_unavailable"
    # Aucun code fantôme ne reste en base ni ne bloque un nouvel essai.
    assert not PhoneVerification.objects.exists()


def test_phone_status(unverified_client):
    assert unverified_client.get(STATUS).data["has_active_code"] is False
    unverified_client.post(SEND)
    data = unverified_client.get(STATUS).data
    assert data["has_active_code"] is True and data["phone_verified"] is False
    assert 0 < data["resend_available_in"] <= 60
