import pytest

from apps.accounts.models import SecurityLog
from apps.accounts.services.security_log import log_event
from conftest import DEFAULT_PASSWORD, last_sms_code

pytestmark = pytest.mark.django_db


def test_log_refuses_sensitive_keys(user):
    for key in ("password", "code", "token", "refresh", "access", "otp"):
        with pytest.raises(ValueError):
            log_event(SecurityLog.Event.LOGIN_FAILED, user=user, **{key: "secret"})


def test_full_journey_never_writes_secrets_to_security_log(api_client, settings):
    settings.OTP_DEV_EXPOSE_CODE = False
    register = api_client.post(
        "/api/v1/auth/register/",
        {
            "first_name": "Yawa",
            "last_name": "Dzifa",
            "phone_number": "+22892000000",
            "password": DEFAULT_PASSWORD,
            "password_confirmation": DEFAULT_PASSWORD,
            "accept_terms": True,
        },
        format="json",
    )
    access = register.data["access"]
    code = last_sms_code()
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    api_client.post("/api/v1/auth/phone/verify-otp/", {"code": code}, format="json")
    api_client.post("/api/v1/auth/login/", {"phone_number": "+22892000000", "password": "mauvais-mdp"}, format="json")

    dump = str(list(SecurityLog.objects.values("details", "user_agent", "phone_number")))
    for secret in (DEFAULT_PASSWORD, "mauvais-mdp", code, access, register.cookies["pmt_refresh"].value):
        assert secret not in dump
    events = set(SecurityLog.objects.values_list("event", flat=True))
    assert {"REGISTERED", "OTP_SENT", "PHONE_VERIFIED", "LOGIN_FAILED", "ROLE_GRANTED"} <= events


def test_access_denied_is_logged_with_context(auth_client):
    auth_client.get("/api/v1/auth/role-requests/?scope=all")
    log = SecurityLog.objects.get(event="ACCESS_DENIED")
    assert log.user == auth_client.user
    assert log.details["path"] == "/api/v1/auth/role-requests/"
    assert log.details["method"] == "GET"
