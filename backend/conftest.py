"""Fixtures partagées par toutes les suites de tests backend."""

import re

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.core.sms import SimulatedSmsBackend

DEFAULT_PASSWORD = "Mot-de-passe-2026"


@pytest.fixture(autouse=True)
def _isolate_state():
    """Compteurs de limitation (cache) et boîte d'envoi SMS simulée remis à zéro à chaque test."""
    cache.clear()
    SimulatedSmsBackend.clear_outbox()
    yield
    cache.clear()
    SimulatedSmsBackend.clear_outbox()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def sms_outbox():
    return SimulatedSmsBackend.outbox


def last_sms_code(phone_number: str | None = None) -> str:
    """Code à 6 chiffres du dernier SMS simulé (éventuellement pour un numéro donné)."""
    messages = [m for m in SimulatedSmsBackend.outbox if phone_number is None or m.to == phone_number]
    assert messages, "aucun SMS simulé"
    return re.search(r"\b(\d{6})\b", messages[-1].body).group(1)


@pytest.fixture
def make_user(db):
    from apps.accounts.models import User
    from apps.accounts.services.roles import grant_default_role

    counter = {"n": 0}

    def _make(phone_number=None, password=DEFAULT_PASSWORD, phone_verified=True, roles=(), **extra):
        from apps.accounts.models import Role
        from apps.accounts.services.roles import grant_role

        counter["n"] += 1
        phone_number = phone_number or f"+2289000{counter['n']:04d}"
        user = User.objects.create_user(
            phone_number,
            password=password,
            first_name=extra.pop("first_name", "Ama"),
            last_name=extra.pop("last_name", "Mensah"),
            **extra,
        )
        user.phone_verified = phone_verified
        user.save()
        grant_default_role(user)
        for code in roles:
            grant_role(user, Role.objects.get(code=code))
        return user

    return _make


@pytest.fixture
def user(make_user):
    return make_user()


def login(client: APIClient, phone_number: str, password: str = DEFAULT_PASSWORD):
    """Connexion réelle via l'API ; place l'access token dans les en-têtes du client."""
    response = client.post("/api/v1/auth/login/", {"phone_number": phone_number, "password": password}, format="json")
    assert response.status_code == 200, response.content
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return response


@pytest.fixture
def auth_client(api_client, user):
    login(api_client, user.phone_number)
    api_client.user = user
    return api_client


@pytest.fixture
def admin_client(make_user):
    client = APIClient()
    admin = make_user(roles=("ADMIN",))
    login(client, admin.phone_number)
    client.user = admin
    return client


# --------------------------------------------------------------------------
# Phase 3 : professionnels, fichiers, localités
# --------------------------------------------------------------------------
def make_image_bytes(fmt: str = "JPEG", size=(1200, 900), with_gps: bool = False) -> bytes:
    """Image réelle générée par Pillow ; avec `with_gps`, des métadonnées EXIF de position sont ajoutées."""
    import io

    from PIL import Image

    image = Image.new("RGB", size, (31, 94, 59))
    buffer = io.BytesIO()
    kwargs = {}
    if with_gps:
        exif = Image.Exif()
        exif[0x8825] = {1: "N", 2: (6.0, 8.0, 15.0), 3: "E", 4: (1.0, 13.0, 30.0)}  # GPSInfo : Lomé
        exif[0x010F] = "AppareilTest"  # Make
        kwargs["exif"] = exif
    image.save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


@pytest.fixture
def image_upload():
    from django.core.files.uploadedfile import SimpleUploadedFile

    def _make(name="photo.jpg", fmt="JPEG", content=None, **kwargs):
        data = content if content is not None else make_image_bytes(fmt, **kwargs)
        return SimpleUploadedFile(name, data, content_type="image/jpeg")

    return _make


@pytest.fixture
def pro_client(make_user):
    """Client connecté d'un utilisateur ayant le rôle PROFESSIONAL (sans profil créé)."""
    client = APIClient()
    user = make_user(roles=("PROFESSIONAL",))
    login(client, user.phone_number)
    client.user = user
    return client


@pytest.fixture
def pro_with_profile(pro_client):
    response = pro_client.post("/api/v1/profiles/")
    assert response.status_code == 201, response.content
    pro_client.profile_slug = response.data["slug"]
    return pro_client


@pytest.fixture
def togo_locations(db):
    """Localités de TEST (préfecture/commune/quartier fictifs, uniquement pour les tests)."""
    from apps.locations.models import Location

    maritime = Location.objects.get(code="TG-M")
    plateaux = Location.objects.get(code="TG-P")
    prefecture = Location.objects.create(name="Préfecture Test", location_type="PREFECTURE", parent=maritime)
    commune = Location.objects.create(name="Commune Test", location_type="COMMUNE", parent=prefecture)
    quarter = Location.objects.create(name="Quartier Test", location_type="QUARTER", parent=commune)
    other_prefecture = Location.objects.create(name="Autre Préfecture", location_type="PREFECTURE", parent=plateaux)
    return {
        "region": maritime,
        "other_region": plateaux,
        "prefecture": prefecture,
        "commune": commune,
        "quarter": quarter,
        "other_prefecture": other_prefecture,
    }


# --------------------------------------------------------------------------
# Phase 4 : demandes, propositions, messagerie, avis
# --------------------------------------------------------------------------
@pytest.fixture
def professions(db):
    from apps.professions.models import Profession

    return {
        "couturier": Profession.objects.get(slug="couturier-couturiere"),
        "macon": Profession.objects.get(slug="macon"),
        "soudeur": Profession.objects.get(slug="soudeur"),
    }


@pytest.fixture
def client_api(make_user):
    """Client connecté (rôle CLIENT, téléphone vérifié)."""
    api = APIClient()
    user = make_user(first_name="Kofi", last_name="Adjovi")
    login(api, user.phone_number)
    api.user = user
    return api


@pytest.fixture
def make_pro(make_user, professions, db):
    """Fabrique de professionnels : rôle actif, profil PUBLIÉ pour le métier demandé."""
    from apps.locations.models import Location

    def _make(profession="couturier", publish=True, region_code="TG-M", **user_kwargs):
        api = APIClient()
        user = make_user(roles=("PROFESSIONAL",), **user_kwargs)
        login(api, user.phone_number)
        assert api.post("/api/v1/profiles/").status_code == 201
        api.patch(
            "/api/v1/profiles/me/",
            {
                "professional_title": f"Pro {profession}",
                "short_description": "Professionnel de test",
                "main_profession": professions[profession].pk,
                "region": Location.objects.get(code=region_code).pk,
            },
            format="json",
        )
        if publish:
            assert api.post("/api/v1/profiles/me/publish/").status_code == 200
        api.user = user
        api.profile = user.professional_profile
        return api

    return _make


@pytest.fixture
def request_payload(professions):
    def _payload(**overrides):
        data = {
            "title": "Robe de cérémonie sur mesure",
            "description": "Je souhaite une robe en pagne pour un mariage en décembre, avec broderie.",
            "category": professions["couturier"].category_id,
            "profession": professions["couturier"].pk,
            "urgency": "NORMAL",
            "budget_min": 20000,
            "budget_max": 60000,
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def published_request(client_api, request_payload):
    """Demande publiée par `client_api` (retourne les données de l'API)."""
    created = client_api.post("/api/v1/service-requests/", request_payload(), format="json")
    assert created.status_code == 201, created.content
    published = client_api.post(f"/api/v1/service-requests/{created.data['id']}/publish/")
    assert published.status_code == 200, published.content
    return published.data


PROPOSAL = {
    "description": "Je réalise la robe en 10 jours avec tissu fourni par vos soins.",
    "amount": 35000,
    "delay_days": 10,
}


@pytest.fixture
def send_proposal():
    def _send(pro_api, request_id, **overrides):
        return pro_api.post("/api/v1/proposals/", {"request": request_id, **PROPOSAL, **overrides}, format="json")

    return _send


@pytest.fixture
def selected_job(client_api, make_pro, published_request, send_proposal):
    """Prestation dont le prestataire est sélectionné (client_api a accepté la proposition de `pro`)."""
    pro = make_pro()
    proposal = send_proposal(pro, published_request["id"])
    assert proposal.status_code == 201, proposal.content
    accepted = client_api.post(f"/api/v1/proposals/{proposal.data['id']}/accept/")
    assert accepted.status_code == 200, accepted.content
    return {"request_id": published_request["id"], "proposal_id": proposal.data["id"], "pro": pro}


@pytest.fixture
def completed_job(client_api, selected_job):
    done = client_api.post(f"/api/v1/service-requests/{selected_job['request_id']}/complete/")
    assert done.status_code == 200, done.content
    return selected_job
