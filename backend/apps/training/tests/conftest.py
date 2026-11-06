"""Fixtures du module Formation (en plus de celles de backend/conftest.py)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.test import APIClient

from apps.organizations.models import OrganizationProfile
from apps.professions.models import Skill
from conftest import login

T = "/api/v1/trainings/"


def as_user(make_user, roles=("TRAINER",), **kwargs):
    api = APIClient()
    user = make_user(roles=roles, **kwargs)
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def trainer_api(make_user):
    return as_user(make_user, ("TRAINER",), first_name="Kossi", last_name="Agbeko")


@pytest.fixture
def other_trainer_api(make_user):
    return as_user(make_user, ("TRAINER",), first_name="Yawo", last_name="Mensah")


@pytest.fixture
def learner_api(make_user):
    return as_user(make_user, ("LEARNER",), first_name="Ama", last_name="Dosseh")


@pytest.fixture
def make_learner(make_user):
    return lambda **kwargs: as_user(make_user, ("LEARNER",), **kwargs)


@pytest.fixture
def skills(db):
    return [
        Skill.objects.create(name=name) for name in ("Patronage de test", "Assemblage de test", "Finitions de test")
    ]


@pytest.fixture
def training_payload(professions, skills):
    def _payload(**overrides):
        today = timezone.localdate()
        data = {
            "title": "Initiation à la couture sur mesure",
            "description": (
                "Apprenez à couper, assembler et finir des vêtements sur mesure, du patron à la livraison au client."
            ),
            "category": professions["couturier"].category_id,
            "profession": professions["couturier"].pk,
            "skills": [skills[0].pk, skills[1].pk],
            "objectives": "Savoir réaliser une chemise et une robe simples.",
            "level": "BEGINNER",
            "duration_hours": 60,
            "training_type": "WORKSHOP",
            "modality": "IN_PERSON",
            "price": 25000,
            "capacity": 2,
            "start_date": (today + timedelta(days=20)).isoformat(),
            "end_date": (today + timedelta(days=80)).isoformat(),
            "program": "Semaine 1 : matériel et mesures. Semaine 2 : coupe. Semaines 3 à 8 : assemblage et finitions.",
            "address": "Atelier Kossi, quartier Bè, Lomé",
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def draft_training(trainer_api, training_payload):
    response = trainer_api.post(T, training_payload(), format="json")
    assert response.status_code == 201, response.content
    return response.data


@pytest.fixture
def published_training(trainer_api, draft_training):
    response = trainer_api.post(f"{T}{draft_training['id']}/publish/")
    assert response.status_code == 200, response.content
    return response.data


APPLICATION = {"motivation": "Je veux apprendre la couture pour ouvrir mon propre atelier.", "experience": "Aucune"}


@pytest.fixture
def apply():
    def _apply(api, training_id, **overrides):
        return api.post(f"{T}{training_id}/applications/", {**APPLICATION, **overrides}, format="json")

    return _apply


@pytest.fixture
def accepted_learner(trainer_api, published_training, learner_api, apply):
    """Apprenant accepté dans la formation publiée."""
    application = apply(learner_api, published_training["id"]).data
    accepted = trainer_api.post(f"/api/v1/training-applications/{application['id']}/accept/", {}, format="json")
    assert accepted.status_code == 200, accepted.content
    return {"application_id": application["id"], "training_id": published_training["id"], "api": learner_api}


@pytest.fixture
def running_training(trainer_api, accepted_learner):
    """Formation démarrée avec un apprenant accepté."""
    assert trainer_api.post(f"{T}{accepted_learner['training_id']}/start/").status_code == 200
    return accepted_learner


@pytest.fixture
def make_center(make_user):
    """Centre de formation : propriétaire (rôle TRAINING_CENTER) + organisation active."""

    def _make(name="Centre Kara Métiers"):
        api = as_user(make_user, ("TRAINING_CENTER", "TRAINER"), first_name="Directeur", last_name="Centre")
        center = OrganizationProfile.objects.create(
            owner=api.user,
            organization_name=name,
            slug=slugify(name),
            organization_type=OrganizationProfile.OrganizationType.TRAINING_CENTER,
            description="Centre agréé de test.",
        )
        api.center = center
        return api

    return _make
