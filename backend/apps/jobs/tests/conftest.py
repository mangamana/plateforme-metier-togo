"""Fixtures du module Emploi et missions (en plus de celles de backend/conftest.py)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.test import APIClient

from apps.organizations.models import OrganizationProfile
from apps.professions.models import Skill
from conftest import login

JOBS = "/api/v1/jobs/"
MISSIONS = "/api/v1/missions/"


def as_user(make_user, roles=(), **kwargs):
    api = APIClient()
    user = make_user(roles=roles, **kwargs)
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def recruiter_api(make_user):
    return as_user(make_user, ("RECRUITER",), first_name="Esso", last_name="Recruteur")


@pytest.fixture
def other_recruiter_api(make_user):
    return as_user(make_user, ("RECRUITER",), first_name="Afi", last_name="Autre")


@pytest.fixture
def candidate_api(make_user):
    return as_user(make_user, (), first_name="Kodjo", last_name="Candidat")


@pytest.fixture
def make_candidate(make_user):
    return lambda **kwargs: as_user(make_user, (), **kwargs)


@pytest.fixture
def company(recruiter_api):
    org = OrganizationProfile.objects.create(
        owner=recruiter_api.user,
        organization_name="Atelier Kara Bois",
        slug=slugify("Atelier Kara Bois"),
        organization_type=OrganizationProfile.OrganizationType.COMPANY,
        description="Menuiserie à Kara.",
    )
    return org


@pytest.fixture
def skills(db):
    return [Skill.objects.create(name=name) for name in ("Ponçage de test", "Assemblage bois de test")]


@pytest.fixture
def job_payload(professions, skills):
    def _payload(**overrides):
        today = timezone.localdate()
        data = {
            "opportunity_type": "FIXED_TERM",
            "title": "Menuisier qualifié pour atelier",
            "description": (
                "Nous recherchons un menuisier pour fabriquer des meubles sur mesure dans notre atelier de Kara."
            ),
            "category": professions["macon"].category_id,
            "profession": professions["macon"].pk,
            "skills": [skills[0].pk],
            "positions": 1,
            "experience": "JUNIOR",
            "compensation_min": 80000,
            "compensation_max": 120000,
            "compensation_period": "MONTH",
            "start_date": (today + timedelta(days=15)).isoformat(),
            "end_date": (today + timedelta(days=200)).isoformat(),
            "application_deadline": (today + timedelta(days=10)).isoformat(),
            "work_mode": "IN_PERSON",
            "locality_details": "Kara centre",
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def mission_payload(professions):
    def _payload(**overrides):
        today = timezone.localdate()
        data = {
            "opportunity_type": "DAILY_MISSION",
            "title": "Électricien pour une journée",
            "description": "Besoin d'un électricien pour installer trois prises et un tableau dans une maison à Lomé.",
            "category": professions["couturier"].category_id,
            "positions": 1,
            "compensation_min": 15000,
            "compensation_max": 15000,
            "compensation_period": "TOTAL",
            "start_date": (today + timedelta(days=3)).isoformat(),
            "end_date": (today + timedelta(days=3)).isoformat(),
            "start_time": "08:00",
            "end_time": "17:00",
            "work_mode": "ON_CLIENT_SITE",
            "locality_details": "Lomé, Bè",
            "address_details": "Rue 14, maison bleue",
            "is_urgent": True,
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def published_job(recruiter_api, job_payload):
    created = recruiter_api.post(JOBS, job_payload(), format="json")
    assert created.status_code == 201, created.content
    published = recruiter_api.post(f"{JOBS}{created.data['id']}/publish/")
    assert published.status_code == 200, published.content
    return published.data


@pytest.fixture
def published_mission(candidate_api, mission_payload):
    created = candidate_api.post(MISSIONS, mission_payload(), format="json")
    assert created.status_code == 201, created.content
    published = candidate_api.post(f"{MISSIONS}{created.data['id']}/publish/")
    assert published.status_code == 200, published.content
    return published.data


MESSAGE = {"message": "Je suis menuisier depuis 5 ans et disponible immédiatement."}


@pytest.fixture
def apply():
    def _apply(api, opportunity_id, prefix=JOBS, **overrides):
        return api.post(f"{prefix}{opportunity_id}/applications/", {**MESSAGE, **overrides}, format="json")

    return _apply
