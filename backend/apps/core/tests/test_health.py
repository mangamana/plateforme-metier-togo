from unittest import mock

import pytest
from django.db import OperationalError
from django.urls import reverse

pytestmark = pytest.mark.django_db

SENSITIVE_WORDS = ("password", "secret", "user", "host", "postgres:")


def assert_no_sensitive_data(response):
    body = response.content.decode().lower()
    for word in SENSITIVE_WORDS:
        assert word not in body, f"« {word} » ne doit pas apparaître dans {body}"


def test_health_returns_ok(client):
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "backend"
    assert data["api_version"] == "v1"
    assert "timestamp" in data
    assert_no_sensitive_data(response)


def test_health_url_is_versioned():
    assert reverse("v1:health") == "/api/v1/health/"
    assert reverse("v1:health-db") == "/api/v1/health/db/"


def test_health_db_queries_real_database(client):
    response = client.get("/api/v1/health/db/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "reachable"
    assert data["engine"] == "postgresql"
    assert data["latency_ms"] >= 0
    assert set(data["extensions"]) == {"postgis", "pg_trgm", "unaccent"}
    assert_no_sensitive_data(response)


def test_health_db_returns_503_when_database_unreachable(client):
    with mock.patch("apps.core.services.connection") as fake_connection:
        fake_connection.cursor.side_effect = OperationalError("connection refused to host db user=secret")
        response = client.get("/api/v1/health/db/")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}
    assert_no_sensitive_data(response)


def test_health_rejects_write_methods_with_json_error(client):
    response = client.post("/api/v1/health/", {}, content_type="application/json")
    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"
