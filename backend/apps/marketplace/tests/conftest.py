"""Fixtures de la marketplace (en plus de celles de backend/conftest.py)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from conftest import login

LISTINGS = "/api/v1/marketplace/listings/"
RESERVATIONS = "/api/v1/marketplace/reservations/"


def as_user(user):
    api = APIClient()
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def owner_api(make_user):
    return as_user(make_user(first_name="Kossi", last_name="Loueur"))


@pytest.fixture
def renter_api(make_user):
    return as_user(make_user(first_name="Afi", last_name="Locataire"))


@pytest.fixture
def plain_admin(make_user):
    return as_user(make_user(roles=("ADMIN",)))


@pytest.fixture
def other_api(make_user):
    return as_user(make_user(first_name="Yao", last_name="Autre"))


@pytest.fixture
def listing_payload(professions):
    def _payload(**overrides):
        data = {
            "kind": "SALE",
            "title": "Machine à coudre industrielle",
            "description": "Machine à coudre industrielle en bon état, utilisée deux ans dans un atelier de Lomé.",
            "category": professions["couturier"].category_id,
            "price": 150000,
            "condition": "GOOD",
            "locality_details": "Bè, Lomé",
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def published_sale(owner_api, listing_payload):
    created = owner_api.post(LISTINGS, listing_payload(), format="json")
    assert created.status_code == 201, created.content
    assert owner_api.post(f"{LISTINGS}{created.data['id']}/publish/").status_code == 200
    return created.data["id"]


@pytest.fixture
def published_rental(owner_api, listing_payload):
    created = owner_api.post(
        LISTINGS,
        listing_payload(kind="RENTAL", title="Bétonnière à louer", rental_period="DAY", price=8000),
        format="json",
    )
    assert created.status_code == 201, created.content
    assert owner_api.post(f"{LISTINGS}{created.data['id']}/publish/").status_code == 200
    return created.data["id"]


def day(offset: int):
    return (timezone.localdate() + timedelta(days=offset)).isoformat()
