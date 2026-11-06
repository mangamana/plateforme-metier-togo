import pytest
from rest_framework.test import APIClient

from apps.administration.models import AuditLog
from apps.locations.models import Location
from apps.professions.models import Profession
from apps.profiles import services
from apps.profiles.completion import compute_completion
from apps.profiles.models import ProfessionalProfile
from conftest import login

pytestmark = pytest.mark.django_db
ME = "/api/v1/profiles/me/"


def fill_minimum(client):
    """Renseigne le minimum requis pour publier."""
    couturier = Profession.objects.get(slug="couturier-couturiere")
    response = client.patch(
        ME,
        {
            "professional_title": "Couturière — tenues de cérémonie",
            "short_description": "Création de tenues sur mesure à Lomé.",
            "main_profession": couturier.pk,
            "region": Location.objects.get(code="TG-M").pk,
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    return response


# 1. Création d'un profil professionnel
def test_professional_can_create_profile(pro_client):
    response = pro_client.post("/api/v1/profiles/")
    assert response.status_code == 201
    assert response.data["visibility_status"] == "DRAFT"
    assert response.data["slug"] == "ama-mensah"
    assert response.data["public_name"] == "Ama Mensah"
    assert response.data["completion"]["percentage"] == 0  # rien n'est encore renseigné
    # Créer un profil ne vérifie rien : aucune qualification vérifiée, aucun badge.
    assert pro_client.post("/api/v1/profiles/").status_code == 409


def test_slug_is_unique_and_readable(make_user):
    for _ in range(2):
        user = make_user(roles=("PROFESSIONAL",))
        services.create_professional_profile(user)
    assert sorted(ProfessionalProfile.objects.values_list("slug", flat=True)) == ["ama-mensah", "ama-mensah-2"]


# 2. Refus sans rôle autorisé
def test_profile_creation_requires_professional_role(auth_client):
    response = auth_client.post("/api/v1/profiles/")
    assert response.status_code == 403
    assert not ProfessionalProfile.objects.exists()


def test_profile_endpoints_require_authentication(api_client):
    assert api_client.get(ME).status_code == 401
    assert api_client.post("/api/v1/profiles/").status_code == 401


# 3. Modification de son propre profil
def test_owner_can_update_profile_progressively(pro_with_profile, togo_locations):
    response = pro_with_profile.patch(
        ME, {"biography": "Couturière depuis 12 ans, spécialisée en tenues."}, format="json"
    )
    assert response.status_code == 200
    response = pro_with_profile.patch(
        ME,
        {
            "region": togo_locations["region"].pk,
            "prefecture": togo_locations["prefecture"].pk,
            "commune": togo_locations["commune"].pk,
            "indicative_min_price": 5000,
            "indicative_max_price": 25000,
            "pricing_mode": "FIXED",
            "phone_number_public": "90 11 22 33",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert response.data["biography"].startswith("Couturière")
    assert response.data["commune"]["name"] == "Commune Test"
    assert response.data["phone_number_public"] == "+22890112233"
    assert response.data["currency"] == "XOF"


def test_profile_validation_rules(pro_with_profile, togo_locations):
    cases = [
        ({"indicative_min_price": 30000, "indicative_max_price": 1000}, "indicative_max_price"),
        ({"region": togo_locations["commune"].pk}, "region"),  # mauvais type de localité
        ({"region": togo_locations["region"].pk, "prefecture": togo_locations["other_prefecture"].pk}, "prefecture"),
        ({"latitude": "6.13"}, "latitude"),  # sans longitude
        ({"phone_number_public": "123"}, "phone_number_public"),
        ({"specialties": [Profession.objects.get(slug="macon").specialties.first().pk]}, "specialties"),
    ]
    for data, field in cases:
        response = pro_with_profile.patch(ME, data, format="json")
        assert response.status_code == 400, (data, response.content)
        assert field in response.data["fields"], (data, response.data)


def test_protected_fields_cannot_be_changed_by_owner(pro_with_profile):
    pro_with_profile.patch(
        ME,
        {"visibility_status": "PUBLISHED", "slug": "pirate", "profile_completion_percentage": 100},
        format="json",
    )
    profile = ProfessionalProfile.objects.get()
    assert profile.visibility_status == "DRAFT"
    assert profile.slug == "ama-mensah"
    assert profile.profile_completion_percentage < 100


# 4. Impossible de modifier le profil d'un autre utilisateur
def test_user_cannot_touch_another_profile(pro_with_profile, make_user):
    other = make_user(roles=("PROFESSIONAL",))
    other_client = APIClient()
    login(other_client, other.phone_number)
    other_client.post("/api/v1/profiles/")
    other_client.post("/api/v1/profiles/me/skills/", {"skill_name": "Coupe et patronage"}, format="json")
    other_skill_id = other.professional_profile.skills.get().pk

    # Les routes « me » portent uniquement sur le profil du demandeur ; l'élément d'autrui est introuvable.
    assert (
        pro_with_profile.patch(
            f"/api/v1/profiles/me/skills/{other_skill_id}/", {"level": "EXPERT"}, format="json"
        ).status_code
        == 404
    )
    assert pro_with_profile.delete(f"/api/v1/profiles/me/skills/{other_skill_id}/").status_code == 404
    assert other.professional_profile.skills.get().level == "INTERMEDIATE"


def test_revoked_role_blocks_profile_management(pro_with_profile):
    from apps.accounts.models import Role
    from apps.accounts.services.roles import revoke_role

    revoke_role(pro_with_profile.user, Role.objects.get(code="PROFESSIONAL"))
    assert pro_with_profile.get(ME).status_code == 403


# 5. Publication d'un profil complet
def test_publication_requires_minimum_information(pro_with_profile):
    response = pro_with_profile.post("/api/v1/profiles/me/publish/")
    assert response.status_code == 400
    assert "Intitulé professionnel" in response.data["fields"]["non_field_errors"][0]

    fill_minimum(pro_with_profile)
    response = pro_with_profile.post("/api/v1/profiles/me/publish/")
    assert response.status_code == 200
    assert response.data["visibility_status"] == "PUBLISHED"
    assert response.data["publication"]["published_at"]


def test_publication_requires_verified_phone(api_client, make_user):
    user = make_user(roles=("PROFESSIONAL",), phone_verified=False)
    login(api_client, user.phone_number)
    api_client.post("/api/v1/profiles/")
    fill_minimum(api_client)
    response = api_client.post("/api/v1/profiles/me/publish/")
    assert response.status_code == 400
    assert "téléphone vérifié" in response.data["fields"]["non_field_errors"][0]


def test_unpublish_returns_to_draft(pro_with_profile):
    fill_minimum(pro_with_profile)
    pro_with_profile.post("/api/v1/profiles/me/publish/")
    response = pro_with_profile.post("/api/v1/profiles/me/unpublish/")
    assert response.data["visibility_status"] == "DRAFT"
    assert APIClient().get(f"/api/v1/profiles/{pro_with_profile.profile_slug}/").status_code == 404


# 6. Impossible de publier un profil suspendu
def test_suspended_profile_cannot_be_published(pro_with_profile, make_user):
    fill_minimum(pro_with_profile)
    admin = make_user(is_superuser=True, is_staff=True)
    profile = ProfessionalProfile.objects.get()
    services.suspend(profile, admin, "Signalement vérifié")

    response = pro_with_profile.post("/api/v1/profiles/me/publish/")
    assert response.status_code == 403
    assert response.data["code"] == "profile_suspended"
    assert pro_with_profile.post("/api/v1/profiles/me/unpublish/").status_code == 403
    assert AuditLog.objects.filter(action="profile.suspended", actor=admin).exists()


# 7. Consultation d'un profil public
def test_public_profile_is_visible_once_published(pro_with_profile):
    public_url = f"/api/v1/profiles/{pro_with_profile.profile_slug}/"
    visitor = APIClient()
    assert visitor.get(public_url).status_code == 404  # brouillon

    fill_minimum(pro_with_profile)
    pro_with_profile.post("/api/v1/profiles/me/publish/")
    response = visitor.get(public_url)
    assert response.status_code == 200
    assert response.data["public_name"] == "Ama Mensah"
    assert response.data["main_profession"]["name"] == "Couturier / Couturière"
    assert response.data["location"]["label"] == "Maritime"
    assert response.data["pricing"]["is_indicative"] is True
    assert response.data["verifications"] == {"phone_verified": True, "verified_qualifications": 0, "badges": []}


def test_public_profile_hidden_when_account_inactive_or_role_revoked(pro_with_profile):
    from apps.accounts.models import Role
    from apps.accounts.services.roles import revoke_role

    fill_minimum(pro_with_profile)
    pro_with_profile.post("/api/v1/profiles/me/publish/")
    url = f"/api/v1/profiles/{pro_with_profile.profile_slug}/"
    revoke_role(pro_with_profile.user, Role.objects.get(code="PROFESSIONAL"))
    assert APIClient().get(url).status_code == 404


# 8. Non-exposition des données privées
def test_public_profile_never_exposes_private_data(pro_with_profile, togo_locations):
    user = pro_with_profile.user
    user.email = "prive@example.tg"
    user.save()
    fill_minimum(pro_with_profile)
    pro_with_profile.patch(
        ME,
        {
            "prefecture": togo_locations["prefecture"].pk,
            "commune": togo_locations["commune"].pk,
            "quarter": togo_locations["quarter"].pk,
            "address_details": "Maison bleue derrière la pharmacie",
            "latitude": "6.137500",
            "longitude": "1.212300",
            "public_location_precision": "PREFECTURE",
        },
        format="json",
    )
    pro_with_profile.post("/api/v1/profiles/me/publish/")
    response = APIClient().get(f"/api/v1/profiles/{pro_with_profile.profile_slug}/")
    body = response.content.decode()

    for secret in (
        user.phone_number,
        "prive@example.tg",
        "Maison bleue",
        "6.137",
        "1.2123",
        "Quartier Test",
        "Commune Test",
        "address",
        "latitude",
        "token",
        "password",
    ):
        assert secret not in body, secret
    # Localisation approximative au niveau choisi (préfecture).
    assert response.data["location"]["label"] == "Préfecture Test, Maritime"
    assert response.data["contacts"] == {"phone": "", "email": "", "website": ""}


# 19. Disponibilité
def test_update_availability(pro_with_profile):
    response = pro_with_profile.patch(
        "/api/v1/profiles/me/availability/",
        {"availability_status": "BUSY", "availability_message": "Disponible à partir du 15."},
        format="json",
    )
    assert response.status_code == 200
    assert response.data["availability_status"] == "BUSY"
    assert response.data["is_available"] is False
    assert response.data["availability_updated_at"]
    assert (
        pro_with_profile.patch(
            "/api/v1/profiles/me/availability/", {"availability_status": "EN_VACANCES"}, format="json"
        ).status_code
        == 400
    )


# 20. Calcul du pourcentage de complétion
def test_completion_is_transparent_and_recomputed(pro_with_profile, togo_locations):
    profile = ProfessionalProfile.objects.get()
    percentage, criteria = compute_completion(profile)
    assert sum(c["weight"] for c in criteria) == 100
    assert percentage == 0
    assert {c["key"] for c in criteria} == {
        "presentation",
        "biography",
        "photo",
        "main_profession",
        "skills",
        "background",
        "languages",
        "location",
        "availability",
        "portfolio",
    }

    fill_minimum(pro_with_profile)  # présentation 10 + métier 15 + région 10
    profile.refresh_from_db()
    assert profile.profile_completion_percentage == 35

    pro_with_profile.post("/api/v1/profiles/me/skills/", {"skill_name": "Coupe et patronage"}, format="json")
    pro_with_profile.patch("/api/v1/profiles/me/availability/", {"availability_status": "AVAILABLE"}, format="json")
    profile.refresh_from_db()
    assert profile.profile_completion_percentage == 55

    # Une qualification compte comme « parcours », même non vérifiée (complétion ≠ vérification).
    pro_with_profile.post("/api/v1/profiles/me/qualifications/", {"title": "CAP couture"}, format="json")
    response = pro_with_profile.get(ME)
    assert response.data["profile_completion_percentage"] == 65
    background = next(c for c in response.data["completion"]["criteria"] if c["key"] == "background")
    assert background["done"] is True
