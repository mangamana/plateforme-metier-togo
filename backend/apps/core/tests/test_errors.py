from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions

from apps.core.exceptions import api_exception_handler


def call(exc):
    return api_exception_handler(exc, {})


def test_unknown_api_url_returns_json_404(client):
    response = client.get("/api/v1/route-inexistante/")
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json")
    assert response.json() == {"code": "not_found", "message": "Ressource introuvable."}


def test_validation_error_format():
    response = call(exceptions.ValidationError({"phone_number": ["Numéro invalide."]}))
    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert response.data["fields"] == {"phone_number": ["Numéro invalide."]}


def test_validation_error_without_field_is_wrapped():
    response = call(exceptions.ValidationError(["Erreur globale."]))
    assert response.data["fields"] == {"non_field_errors": ["Erreur globale."]}


def test_authentication_and_permission_codes():
    assert call(exceptions.NotAuthenticated()).data["code"] == "not_authenticated"
    assert call(exceptions.PermissionDenied()).data["code"] == "permission_denied"
    assert call(DjangoPermissionDenied()).status_code == 403


def test_django_404_is_converted():
    response = call(Http404())
    assert response.status_code == 404
    assert response.data["code"] == "not_found"


def test_throttled_keeps_retry_after_header():
    response = call(exceptions.Throttled(wait=30))
    assert response.status_code == 429
    assert response.data["code"] == "rate_limited"
    assert response["Retry-After"] == "30"


def test_unexpected_error_hides_details():
    response = call(RuntimeError("mot de passe de la base : secret"))
    assert response.status_code == 500
    assert response.data == {"code": "server_error", "message": "Une erreur interne est survenue."}
