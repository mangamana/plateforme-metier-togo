import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.professions.models import Profession, ProfessionCategory, ProfessionSuggestion, Skill
from apps.professions.normalization import normalize_label
from apps.professions.services import accept_suggestion

pytestmark = pytest.mark.django_db

EXPECTED_CATEGORIES = [
    "Artisanat et textile",
    "Beauté et bien-être",
    "Agriculture",
    "Élevage et pêche",
    "Bâtiment et travaux publics",
    "Bois et menuiserie",
    "Métallurgie et soudure",
    "Électricité et électronique",
    "Plomberie et installations",
    "Réparation et maintenance",
    "Alimentation et restauration",
    "Transport et logistique",
    "Services à la personne",
    "Services numériques et informatiques",
    "Commerce et distribution",
    "Enseignement et formation",
    "Communication et création",
    "Autres métiers",
]


def test_initial_categories_in_order():
    response = APIClient().get("/api/v1/professions/categories/")
    assert response.status_code == 200
    assert [c["name"] for c in response.data] == EXPECTED_CATEGORIES
    digital = next(c for c in response.data if c["slug"] == "services-numeriques-et-informatiques")
    assert digital["profession_count"] == 7


def test_professions_filter_search_and_detail():
    client = APIClient()
    category = ProfessionCategory.objects.get(slug="beaute-et-bien-etre")
    names = [p["name"] for p in client.get(f"/api/v1/professions/?category={category.pk}").data]
    assert "Coiffeur / Coiffeuse" in names and "Maçon" not in names

    # Recherche sans accents.
    assert [p["name"] for p in client.get("/api/v1/professions/?q=macon").data] == ["Maçon"]

    soudeur = Profession.objects.get(slug="soudeur")
    detail = client.get(f"/api/v1/professions/{soudeur.pk}/").data
    assert detail["category"]["name"] == "Métallurgie et soudure"
    assert "Soudure à l'arc" in [s["name"] for s in detail["specialties"]]
    assert "Soudure à l'arc" in [s["name"] for s in detail["skills"]]
    assert len(client.get(f"/api/v1/professions/{soudeur.pk}/specialties/").data) == 3


def test_deactivated_profession_is_hidden_without_code_change():
    profession = Profession.objects.get(slug="maçon".replace("ç", "c"))
    profession.is_active = False
    profession.save()
    assert APIClient().get("/api/v1/professions/?q=macon").data == []
    assert APIClient().get(f"/api/v1/professions/{profession.pk}/").status_code == 404


def test_admin_can_add_profession_without_code():
    category = ProfessionCategory.objects.get(slug="autres-metiers")
    Profession.objects.create(name="Vulcanisateur", category=category)
    names = [p["name"] for p in APIClient().get(f"/api/v1/professions/?category={category.pk}").data]
    assert names == ["Vulcanisateur"]


def test_skill_autocomplete_tolerates_accents_and_typos():
    client = APIClient()
    assert "Soudure à l'arc" in [s["name"] for s in client.get("/api/v1/skills/?q=soudure a l").data]
    assert "Maçonnerie" in [s["name"] for s in client.get("/api/v1/skills/?q=maconerie").data]  # faute de frappe
    assert normalize_label("  Soudure  À l'Arc ") == "soudure a l'arc"


def test_skill_names_are_unique_after_normalization():
    with pytest.raises(IntegrityError):
        Skill.objects.create(name="MAÇONNERIE")


def test_suggest_missing_profession(auth_client, make_user):
    category = ProfessionCategory.objects.get(slug="autres-metiers")
    response = auth_client.post(
        "/api/v1/professions/suggestions/", {"name": "Vulcanisateur", "category": category.pk}, format="json"
    )
    assert response.status_code == 201 and response.data["status"] == "PENDING"
    duplicate = auth_client.post("/api/v1/professions/suggestions/", {"name": "Maçon"}, format="json")
    assert duplicate.status_code == 400
    assert APIClient().post("/api/v1/professions/suggestions/", {"name": "Test"}, format="json").status_code == 401

    admin = make_user(is_superuser=True, is_staff=True)
    profession = accept_suggestion(ProfessionSuggestion.objects.get(), admin)
    assert profession.name == "Vulcanisateur" and profession.category == category
