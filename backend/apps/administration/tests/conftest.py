"""Fixtures du Super Dashboard (en plus de celles de backend/conftest.py)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from conftest import DEFAULT_PASSWORD, login

ADMIN = "/api/v1/admin/"


def as_user(user):
    api = APIClient()
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(
        "+22890009999", password=DEFAULT_PASSWORD, first_name="Super", last_name="Admin"
    )


@pytest.fixture
def super_api(superuser):
    return as_user(superuser)


@pytest.fixture
def plain_admin_api(make_user):
    return as_user(make_user(roles=("ADMIN",), first_name="Simple", last_name="Admin"))


@pytest.fixture
def moderator_api(make_user):
    return as_user(make_user(roles=("MODERATOR",)))


@pytest.fixture
def pro_api(make_user):
    return as_user(make_user(roles=("PROFESSIONAL",)))


@pytest.fixture
def member_api(make_user):
    return as_user(make_user())
