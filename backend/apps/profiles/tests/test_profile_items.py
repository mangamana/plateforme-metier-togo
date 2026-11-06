import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.administration.models import AuditLog
from apps.professions.models import Skill
from apps.profiles.models import ProfessionalQualification, ProfileReport
from conftest import login

pytestmark = pytest.mark.django_db
BASE = "/api/v1/profiles/me"


# 9. Ajout et suppression d'une compétence
def test_add_update_and_delete_skill(pro_with_profile):
    skill = Skill.objects.get(name="Coupe et patronage")
    response = pro_with_profile.post(
        f"{BASE}/skills/",
        {"skill_id": skill.pk, "level": "ADVANCED", "years_of_practice": 8, "is_primary": True},
        format="json",
    )
    assert response.status_code == 201, response.content
    assert response.data["skill"]["name"] == "Coupe et patronage"
    assert response.data["level_label"] == "Avancé"
    skill_link = response.data["id"]

    # Doublon refusé.
    assert pro_with_profile.post(f"{BASE}/skills/", {"skill_id": skill.pk}, format="json").status_code == 409

    response = pro_with_profile.patch(f"{BASE}/skills/{skill_link}/", {"level": "EXPERT"}, format="json")
    assert response.data["level"] == "EXPERT"
    assert pro_with_profile.delete(f"{BASE}/skills/{skill_link}/").status_code == 204
    assert pro_with_profile.get(f"{BASE}/skills/").data == []


def test_skill_by_name_reuses_existing_skill_without_duplicate(pro_with_profile):
    before = Skill.objects.count()
    response = pro_with_profile.post(f"{BASE}/skills/", {"skill_name": "  coupe ET patronage "}, format="json")
    assert response.status_code == 201
    assert response.data["skill"]["name"] == "Coupe et patronage"
    assert Skill.objects.count() == before


def test_new_skill_is_proposed_for_review(pro_with_profile):
    response = pro_with_profile.post(f"{BASE}/skills/", {"skill_name": "Teinture au batik"}, format="json")
    assert response.status_code == 201
    skill = Skill.objects.get(name="Teinture au batik")
    assert skill.status == Skill.Status.PENDING
    assert skill.created_by == pro_with_profile.user
    # Une compétence proposée n'apparaît pas dans l'autocomplétion des autres utilisateurs.
    names = [s["name"] for s in APIClient().get("/api/v1/skills/?q=batik").data]
    assert "Teinture au batik" not in names
    assert "Teinture au batik" in [s["name"] for s in pro_with_profile.get("/api/v1/skills/?q=batik").data]


# 10. Ajout et modification d'une expérience
def test_add_and_update_experience(pro_with_profile, togo_locations):
    response = pro_with_profile.post(
        f"{BASE}/experiences/",
        {
            "position": "Couturière",
            "organization": "Atelier Dzidzo",
            "start_date": "2015-03-01",
            "end_date": "2019-06-30",
            "location": togo_locations["commune"].pk,
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    assert response.data["location_label"] == "Commune Test, Préfecture Test, Maritime"
    experience_id = response.data["id"]

    response = pro_with_profile.patch(f"{BASE}/experiences/{experience_id}/", {"is_current": True}, format="json")
    assert response.data["is_current"] is True
    assert response.data["end_date"] is None

    invalid = pro_with_profile.post(
        f"{BASE}/experiences/", {"position": "X", "start_date": "2020-01-01", "end_date": "2019-01-01"}, format="json"
    )
    assert invalid.status_code == 400 and "end_date" in invalid.data["fields"]
    future = pro_with_profile.post(f"{BASE}/experiences/", {"position": "X", "start_date": "2999-01-01"}, format="json")
    assert future.status_code == 400 and "start_date" in future.data["fields"]


# 11. Ajout d'une qualification (statut non modifiable par le titulaire)
def test_add_qualification_stays_declared(pro_with_profile):
    response = pro_with_profile.post(
        f"{BASE}/qualifications/",
        {
            "title": "CAP couture",
            "issuing_organization": "CRETFP",
            "issue_date": "2014-07-01",
            "verification_status": "VERIFIED",
        },
        format="json",
    )
    assert response.status_code == 201
    assert response.data["verification_status"] == "DECLARED"
    assert response.data["verification_status_label"] == "Déclarée (non vérifiée)"
    qualification_id = response.data["id"]
    pro_with_profile.patch(
        f"{BASE}/qualifications/{qualification_id}/", {"verification_status": "VERIFIED"}, format="json"
    )
    assert ProfessionalQualification.objects.get().verification_status == "DECLARED"


# 12. Protection des documents privés
def test_qualification_document_is_private(pro_with_profile, make_user, image_upload):
    from django.conf import settings

    qualification_id = pro_with_profile.post(f"{BASE}/qualifications/", {"title": "CAP"}, format="json").data["id"]
    pdf = SimpleUploadedFile(
        "diplome.pdf", b"%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF", "application/pdf"
    )
    response = pro_with_profile.post(
        f"{BASE}/qualifications/{qualification_id}/document/", {"file": pdf}, format="multipart"
    )
    assert response.status_code == 200, response.content
    assert response.data["has_document"] is True
    assert response.data["verification_status"] == "DECLARED"  # un document ne vaut pas vérification
    assert "url" not in str(response.data).lower()

    qualification = ProfessionalQualification.objects.get()
    # Stocké hors du dossier des médias publics.
    assert str(settings.PRIVATE_MEDIA_ROOT) in qualification.document.path
    assert str(settings.MEDIA_ROOT) not in qualification.document.path

    download = f"/api/v1/profiles/qualifications/{qualification_id}/document/"
    owner_response = pro_with_profile.get(download)
    assert owner_response.status_code == 200
    assert owner_response["Content-Disposition"].startswith("attachment")
    assert owner_response["Cache-Control"] == "private, no-store"
    assert b"".join(owner_response.streaming_content).startswith(b"%PDF")

    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(download).status_code == 404
    assert APIClient().get(download).status_code == 401

    admin = APIClient()
    admin_user = make_user(is_superuser=True, is_staff=True)
    login(admin, admin_user.phone_number)
    assert admin.get(download).status_code == 200
    assert AuditLog.objects.filter(action="qualification.document_viewed", actor=admin_user).exists()

    # Le profil public n'expose jamais le document.
    public = pro_with_profile.get(f"{BASE}/preview/").content.decode()
    assert "diplome" not in public and "qualifications/" not in public


def test_document_type_is_checked(pro_with_profile):
    qualification_id = pro_with_profile.post(f"{BASE}/qualifications/", {"title": "CAP"}, format="json").data["id"]
    fake_pdf = SimpleUploadedFile("diplome.pdf", b"MZ\x90\x00 executable", "application/pdf")
    response = pro_with_profile.post(
        f"{BASE}/qualifications/{qualification_id}/document/", {"file": fake_pdf}, format="multipart"
    )
    assert response.status_code == 400
    assert not ProfessionalQualification.objects.get().document


# Langues
def test_languages(pro_with_profile):
    languages = APIClient().get("/api/v1/languages/").data
    names = [lang["name"] for lang in languages]
    for expected in ("Français", "Éwé", "Mina (gen)", "Kabiyè", "Tem (kotokoli)", "Hausa", "Anglais"):
        assert expected in names
    ewe = next(lang for lang in languages if lang["name"] == "Éwé")
    response = pro_with_profile.post(f"{BASE}/languages/", {"language_id": ewe["id"], "level": "NATIVE"}, format="json")
    assert response.status_code == 201 and response.data["level_label"] == "Langue maternelle"
    assert pro_with_profile.post(f"{BASE}/languages/", {"language_id": ewe["id"]}, format="json").status_code == 409


# 18. Plusieurs zones d'intervention
def test_multiple_service_areas(pro_with_profile, togo_locations):
    for key, radius in (("commune", 10), ("other_prefecture", None), ("other_region", None)):
        response = pro_with_profile.post(
            f"{BASE}/service-areas/", {"location": togo_locations[key].pk, "radius_km": radius}, format="json"
        )
        assert response.status_code == 201, response.content
    areas = pro_with_profile.get(f"{BASE}/service-areas/").data
    assert len(areas) == 3
    assert {a["location_label"] for a in areas} >= {"Commune Test, Préfecture Test, Maritime", "Plateaux"}
    duplicate = pro_with_profile.post(
        f"{BASE}/service-areas/", {"location": togo_locations["commune"].pk}, format="json"
    )
    assert duplicate.status_code == 409
    area_id = areas[0]["id"]
    assert pro_with_profile.delete(f"{BASE}/service-areas/{area_id}/").status_code == 204


# Photos de profil
def test_profile_photo_upload_strips_metadata(pro_with_profile, image_upload):
    from PIL import Image

    response = pro_with_profile.post(
        f"{BASE}/photos/",
        {"kind": "profile", "file": image_upload("moi.jpg", with_gps=True, size=(3000, 2000))},
        format="multipart",
    )
    assert response.status_code == 200, response.content
    assert response.data["profile_photo_url"].endswith(".webp")
    from apps.profiles.models import ProfessionalProfile

    profile = ProfessionalProfile.objects.get()
    with Image.open(profile.profile_photo.path) as stored:
        assert stored.format == "WEBP"
        assert max(stored.size) == 1600  # redimensionnée
        assert not stored.getexif()  # plus aucune métadonnée (dont GPS)
    assert "moi" not in profile.profile_photo.name  # nom aléatoire

    old_path = profile.profile_photo.path
    pro_with_profile.post(f"{BASE}/photos/", {"kind": "profile", "file": image_upload()}, format="multipart")
    import os

    assert not os.path.exists(old_path)  # l'ancienne photo est supprimée
    assert pro_with_profile.delete(f"{BASE}/photos/profile/").data["profile_photo_url"] is None


# Signalement
def test_report_public_profile(pro_with_profile, make_user):
    from apps.locations.models import Location
    from apps.professions.models import Profession

    pro_with_profile.patch(
        f"{BASE}/",
        {
            "professional_title": "Couturière",
            "short_description": "Sur mesure",
            "main_profession": Profession.objects.first().pk,
            "region": Location.objects.get(code="TG-M").pk,
        },
        format="json",
    )
    pro_with_profile.post(f"{BASE}/publish/")
    reporter = APIClient()
    login(reporter, make_user().phone_number)
    url = f"/api/v1/profiles/{pro_with_profile.profile_slug}/report/"
    assert reporter.post(url, {"reason": "FAKE_PROFILE", "details": "Photos copiées"}, format="json").status_code == 201
    assert reporter.post(url, {"reason": "FRAUD"}, format="json").status_code == 409
    assert pro_with_profile.post(url, {"reason": "OTHER"}, format="json").status_code == 409
    assert ProfileReport.objects.count() == 1
