import os

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.portfolios.models import PortfolioItem, PortfolioMedia
from apps.professions.models import Profession
from conftest import login

pytestmark = pytest.mark.django_db
URL = "/api/v1/profiles/me/portfolio/"
MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 200


def create_item(client, **data):
    payload = {"title": "Robe de mariée en wax", "description": "Réalisée en 3 semaines.", **data}
    response = client.post(URL, payload, format="json")
    assert response.status_code == 201, response.content
    return response.data


# 15. Ajout d'une réalisation au portfolio
def test_create_item_without_photo(pro_with_profile):
    profession = Profession.objects.get(slug="couturier-couturiere")
    item = create_item(pro_with_profile, profession=profession.pk, completion_date="2026-05-10")
    assert item["visibility_status"] == "PUBLIC"
    assert item["media"] == []  # aucune photo obligatoire
    assert item["category"]["name"] == "Artisanat et textile"  # déduite du métier
    assert pro_with_profile.get(URL).data[0]["id"] == item["id"]


# 13. Téléversement d'une image autorisée
@pytest.mark.parametrize(("name", "fmt"), [("a.jpg", "JPEG"), ("b.jpeg", "JPEG"), ("c.png", "PNG"), ("d.webp", "WEBP")])
def test_upload_allowed_images(pro_with_profile, image_upload, name, fmt):
    item = create_item(pro_with_profile)
    response = pro_with_profile.post(
        f"{URL}{item['id']}/media/", {"file": image_upload(name, fmt=fmt)}, format="multipart"
    )
    assert response.status_code == 201, response.content
    assert response.data["media_type"] == "IMAGE"
    assert response.data["url"].endswith(".webp") and response.data["thumbnail_url"].endswith(".webp")
    media = PortfolioMedia.objects.get()
    assert name.split(".")[0] != media.file.name.rsplit("/", 1)[-1].split(".")[0]  # nom aléatoire
    # La première image devient l'image principale.
    assert str(PortfolioItem.objects.get().cover_id) == response.data["id"]


# 14. Refus d'un fichier interdit
@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("virus.exe", b"MZ\x90\x00", "Format non autorisé"),
        ("script.php", b"<?php echo 1; ?>", "Format non autorisé"),
        ("page.html", b"<html><script>alert(1)</script></html>", "Format non autorisé"),
        ("fausse.jpg", b"<?php system($_GET['c']); ?>", "ne correspond pas"),
        ("piege.png", b"\xff\xd8\xff\xe0 JPEG renomme en png", "ne correspond pas"),
        ("vide.jpg", b"", "vide"),
    ],
)
def test_forbidden_files_are_rejected(pro_with_profile, name, content, message):
    item = create_item(pro_with_profile)
    upload = SimpleUploadedFile(name, content, content_type="image/jpeg")
    response = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": upload}, format="multipart")
    assert response.status_code == 400, response.content
    assert message in str(response.data["fields"]["file"])
    assert not PortfolioMedia.objects.exists()


def test_oversized_image_is_rejected(pro_with_profile, settings, image_upload):
    settings.MEDIA_LIMITS = {**settings.MEDIA_LIMITS, "image_max_mb": 0}
    item = create_item(pro_with_profile)
    response = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": image_upload()}, format="multipart")
    assert response.status_code == 400
    assert "trop volumineux" in str(response.data["fields"]["file"])


def test_corrupted_image_is_rejected(pro_with_profile):
    item = create_item(pro_with_profile)
    broken = SimpleUploadedFile("casse.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 50, "image/jpeg")
    response = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": broken}, format="multipart")
    assert response.status_code == 400
    assert "illisible" in str(response.data["fields"]["file"])


def test_video_upload_rules(pro_with_profile, settings):
    item = create_item(pro_with_profile)
    video = SimpleUploadedFile("demo.mp4", MP4_BYTES, "video/mp4")
    response = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": video}, format="multipart")
    assert response.status_code == 201 and response.data["media_type"] == "VIDEO"
    second = SimpleUploadedFile("demo2.mp4", MP4_BYTES, "video/mp4")
    assert pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": second}, format="multipart").status_code == 400

    settings.PORTFOLIO_VIDEO_ENABLED = False
    other = create_item(pro_with_profile, title="Autre réalisation")
    third = SimpleUploadedFile("demo3.mp4", MP4_BYTES, "video/mp4")
    assert pro_with_profile.post(f"{URL}{other['id']}/media/", {"file": third}, format="multipart").status_code == 403


def test_cover_featured_visibility_reorder_and_delete(pro_with_profile, image_upload):
    item = create_item(pro_with_profile)
    first = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": image_upload()}, format="multipart").data
    second = pro_with_profile.post(f"{URL}{item['id']}/media/", {"file": image_upload()}, format="multipart").data

    response = pro_with_profile.post(f"{URL}{item['id']}/media/{second['id']}/set-cover/")
    assert response.data["cover_id"] == second["id"]

    response = pro_with_profile.patch(
        f"{URL}{item['id']}/", {"is_featured": True, "visibility_status": "PRIVATE"}, format="json"
    )
    assert response.data["is_featured"] is True and response.data["visibility_status"] == "PRIVATE"

    other = create_item(pro_with_profile, title="Chemise brodée")
    assert pro_with_profile.post(f"{URL}reorder/", {"ids": [other["id"], item["id"]]}, format="json").status_code == 204
    assert PortfolioItem.objects.get(pk=other["id"]).sort_order == 0

    # Supprimer l'image principale : la suivante prend le relais ; les fichiers disparaissent.
    path = PortfolioMedia.objects.get(pk=second["id"]).file.path
    assert pro_with_profile.delete(f"{URL}{item['id']}/media/{second['id']}/").status_code == 204
    assert not os.path.exists(path)
    assert str(PortfolioItem.objects.get(pk=item["id"]).cover_id) == first["id"]

    first_path = PortfolioMedia.objects.get(pk=first["id"]).file.path
    assert pro_with_profile.delete(f"{URL}{item['id']}/").status_code == 204
    assert not os.path.exists(first_path)


# 16. Contrôle des permissions sur les réalisations
def test_portfolio_permissions(pro_with_profile, make_user, image_upload):
    item = create_item(pro_with_profile)
    intruder_user = make_user(roles=("PROFESSIONAL",))
    intruder = APIClient()
    login(intruder, intruder_user.phone_number)
    intruder.post("/api/v1/profiles/")

    assert intruder.get(f"{URL}{item['id']}/").status_code == 404
    assert intruder.patch(f"{URL}{item['id']}/", {"title": "Piraté"}, format="json").status_code == 404
    assert intruder.delete(f"{URL}{item['id']}/").status_code == 404
    assert intruder.post(f"{URL}{item['id']}/media/", {"file": image_upload()}, format="multipart").status_code == 404
    assert APIClient().get(URL).status_code == 401

    client_only = APIClient()
    login(client_only, make_user().phone_number)
    assert client_only.post(URL, {"title": "Test"}, format="json").status_code == 403
    assert PortfolioItem.objects.get().title == "Robe de mariée en wax"


def test_private_items_are_not_public(pro_with_profile):
    create_item(pro_with_profile, title="Réalisation publique")
    create_item(pro_with_profile, title="Réalisation privée", visibility_status="PRIVATE")
    titles = [item["title"] for item in pro_with_profile.get("/api/v1/profiles/me/preview/").data["portfolio"]]
    assert titles == ["Réalisation publique"]
