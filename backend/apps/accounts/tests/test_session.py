import pytest
from rest_framework.test import APIClient

from apps.accounts.models import SecurityLog
from conftest import DEFAULT_PASSWORD, login

pytestmark = pytest.mark.django_db
LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/refresh/"
LOGOUT = "/api/v1/auth/logout/"
ME = "/api/v1/auth/me/"
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


# 4. Connexion valide
def test_valid_login_returns_access_token_and_refresh_cookie(api_client, user):
    response = api_client.post(LOGIN, {"phone_number": "90 00 00 01", "password": DEFAULT_PASSWORD}, format="json")
    assert response.status_code == 200
    assert response.data["access"] and response.data["access_expires_in"] == 600
    assert response.data["user"]["phone_number"] == user.phone_number
    assert response.cookies["pmt_refresh"]["httponly"]
    assert "refresh" not in response.data
    assert SecurityLog.objects.filter(user=user, event="LOGIN_SUCCEEDED").exists()


# 5. Mauvais mot de passe
def test_login_with_wrong_password_is_rejected(api_client, user):
    response = api_client.post(LOGIN, {"phone_number": user.phone_number, "password": "mauvais"}, format="json")
    assert response.status_code == 401
    assert response.data == {"code": "invalid_credentials", "message": "Numéro de téléphone ou mot de passe incorrect."}
    assert "pmt_refresh" not in response.cookies
    log = SecurityLog.objects.get(event="LOGIN_FAILED")
    assert log.phone_number == user.phone_number
    assert "mauvais" not in str(log.details)


def test_unknown_phone_gets_same_error_as_wrong_password(api_client):
    response = api_client.post(LOGIN, {"phone_number": "+22899887766", "password": "x"}, format="json")
    assert response.status_code == 401
    assert response.data["code"] == "invalid_credentials"


def test_inactive_account_cannot_login(api_client, make_user):
    suspended = make_user(is_active=False)
    response = api_client.post(
        LOGIN, {"phone_number": suspended.phone_number, "password": DEFAULT_PASSWORD}, format="json"
    )
    assert response.status_code == 401


def test_repeated_failures_lock_the_phone_number(api_client, user, settings):
    settings.LOGIN_MAX_FAILURES = 3
    for _ in range(3):
        api_client.post(LOGIN, {"phone_number": user.phone_number, "password": "faux"}, format="json")
    # Même avec le bon mot de passe, le numéro est temporairement bloqué.
    response = api_client.post(LOGIN, {"phone_number": user.phone_number, "password": DEFAULT_PASSWORD}, format="json")
    assert response.status_code == 429
    assert response.data["code"] == "account_locked"
    assert int(response["Retry-After"]) > 0
    assert SecurityLog.objects.filter(event="LOGIN_LOCKED").exists()


# 6. Route privée sans authentification
def test_private_route_requires_authentication(api_client):
    response = api_client.get(ME)
    assert response.status_code == 401
    assert response.data["code"] == "not_authenticated"
    assert response["WWW-Authenticate"].startswith("Bearer")


def test_private_route_rejects_forged_token(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer faux.jeton.signature")
    response = api_client.get(ME)
    assert response.status_code == 401
    assert response.data["code"] == "token_not_valid"


# 7. Route privée avec authentification
def test_private_route_with_authentication(auth_client):
    response = auth_client.get(ME)
    assert response.status_code == 200
    assert response.data["phone_number"] == auth_client.user.phone_number


def test_refresh_rotates_token_and_rejects_reuse(api_client, user):
    login(api_client, user.phone_number)
    old_refresh = api_client.cookies["pmt_refresh"].value

    response = api_client.post(REFRESH, **AJAX)
    assert response.status_code == 200 and response.data["access"]
    new_refresh = response.cookies["pmt_refresh"].value
    assert new_refresh != old_refresh

    # Réutiliser l'ancien refresh token (vol éventuel) est refusé.
    replay = APIClient()
    replay.cookies["pmt_refresh"] = old_refresh
    response = replay.post(REFRESH, **AJAX)
    assert response.status_code == 401
    assert response.data["code"] == "session_expired"


def test_refresh_requires_csrf_header(api_client, user):
    login(api_client, user.phone_number)
    response = api_client.post(REFRESH)
    assert response.status_code == 403
    assert response.data["code"] == "csrf_header_missing"


def test_refresh_without_cookie_is_rejected(api_client):
    response = api_client.post(REFRESH, **AJAX)
    assert response.status_code == 401
    assert response.data["code"] == "session_expired"


# 18. Révocation du refresh token à la déconnexion
def test_logout_revokes_refresh_token(api_client, user):
    login(api_client, user.phone_number)
    refresh = api_client.cookies["pmt_refresh"].value

    response = api_client.post(LOGOUT, **AJAX)
    assert response.status_code == 204
    assert response.cookies["pmt_refresh"].value == ""  # cookie supprimé

    replay = APIClient()
    replay.cookies["pmt_refresh"] = refresh
    assert replay.post(REFRESH, **AJAX).status_code == 401
    assert SecurityLog.objects.filter(user=user, event="LOGOUT").exists()


def test_logout_works_with_expired_access_token(api_client, user):
    login(api_client, user.phone_number)
    api_client.credentials(HTTP_AUTHORIZATION="Bearer jeton.expire.invalide")
    assert api_client.post(LOGOUT, **AJAX).status_code == 204


def test_logout_all_invalidates_every_session_immediately(user):
    phone, laptop = APIClient(), APIClient()
    login(phone, user.phone_number)
    login(laptop, user.phone_number)

    assert laptop.post("/api/v1/auth/logout-all/").status_code == 204

    # L'access token encore non expiré du téléphone est refusé (version de jeton changée)...
    assert phone.get(ME).status_code == 401
    # ... et son refresh token aussi.
    assert phone.post(REFRESH, **AJAX).status_code == 401


def test_deactivated_user_loses_access(auth_client):
    auth_client.user.is_active = False
    auth_client.user.save()
    assert auth_client.get(ME).status_code == 401


def test_login_is_rate_limited_per_ip(api_client, monkeypatch):
    from rest_framework.throttling import ScopedRateThrottle

    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "auth_login", "2/min")
    for _ in range(2):
        api_client.post(LOGIN, {"phone_number": "+22899887766", "password": "x"}, format="json")
    response = api_client.post(LOGIN, {"phone_number": "+22899887766", "password": "x"}, format="json")
    assert response.status_code == 429
    assert response.data["code"] == "rate_limited"
    assert "Retry-After" in response
