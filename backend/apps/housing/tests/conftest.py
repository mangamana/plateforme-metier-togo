"""Fixtures des logements (en plus de celles de backend/conftest.py)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from conftest import login

PROPERTIES = "/api/v1/housing/properties/"
VISITS = "/api/v1/housing/visits/"


def as_user(user):
    api = APIClient()
    login(api, user.phone_number)
    api.user = user
    return api


def slot(days: int = 3, hour: int = 10, minute: int = 0) -> str:
    """Date et heure locales (ISO) dans `days` jours, à l'heure donnée."""
    base = timezone.localtime() + timedelta(days=days)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0).isoformat()


@pytest.fixture
def landlord(make_user):
    return as_user(make_user(first_name="Kossi", last_name="Bailleur"))


@pytest.fixture
def client_api(make_user):
    return as_user(make_user(first_name="Afi", last_name="Cliente"))


@pytest.fixture
def other_api(make_user):
    return as_user(make_user(first_name="Yao", last_name="Autre"))


@pytest.fixture
def plain_admin(make_user):
    return as_user(make_user(roles=("ADMIN",)))


@pytest.fixture
def house_payload():
    def _payload(**overrides):
        data = {
            "offer": "RENT",
            "property_type": "HOUSE",
            "title": "Maison de 3 chambres à Agoè",
            "description": "Belle maison de trois chambres avec cour, eau et électricité, proche du marché d'Agoè.",
            "price": 75000,
            "deposit_months": 2,
            "bedrooms": 3,
            "bathrooms": 2,
            "surface_m2": 120,
            "neighborhood": "Agoè",
            "address_details": "Rue 123, derrière la pharmacie",
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def published_house(landlord, house_payload):
    created = landlord.post(PROPERTIES, house_payload(), format="json")
    assert created.status_code == 201, created.content
    assert landlord.post(f"{PROPERTIES}{created.data['id']}/publish/").status_code == 200
    return created.data["id"]
