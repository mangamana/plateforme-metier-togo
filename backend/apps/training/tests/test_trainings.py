from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.locations.models import Location
from apps.training import services
from apps.training.models import Training

pytestmark = pytest.mark.django_db
T = "/api/v1/trainings/"


# --- Création, modification -------------------------------------------------
def test_trainer_creates_a_draft(trainer_api, training_payload):
    response = trainer_api.post(T, training_payload(), format="json")
    assert response.status_code == 201, response.content
    data = response.data
    assert data["status"] == "DRAFT" and data["provider"]["kind"] == "trainer"
    assert data["provider"]["name"] == "Kossi A."  # jamais le nom complet
    assert data["can_edit"] is True and "publish" in data["allowed_actions"]
    assert data["slug"].startswith("initiation-a-la-couture")
    assert trainer_api.user.trainer_profile  # page publique du formateur créée
    assert [t["id"] for t in trainer_api.get(T + "mine/").data["results"]] == [data["id"]]


def test_who_can_create(api_client, make_user, learner_api, training_payload):
    assert api_client.post(T, training_payload(), format="json").status_code == 401
    assert learner_api.post(T, training_payload(), format="json").status_code == 403  # sans rôle formateur
    unverified = APIClient()
    user = make_user(roles=("TRAINER",), phone_verified=False)
    from conftest import login

    login(unverified, user.phone_number)
    refused = unverified.post(T, training_payload(), format="json")
    assert refused.status_code == 403 and refused.data["code"] == "phone_not_verified"
    assert Training.objects.count() == 0


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"title": "abc"}, "title"),
        ({"end_date": "2020-01-01"}, "end_date"),
        ({"price": -5}, "price"),
        ({"category": 99999}, "category"),
        ({"duration_hours": 0}, "duration_hours"),
    ],
)
def test_creation_validation(trainer_api, training_payload, override, field):
    response = trainer_api.post(T, training_payload(**override), format="json")
    assert response.status_code == 400 and field in response.data["fields"]


def test_profession_must_match_category(trainer_api, training_payload, professions):
    other = professions["macon"]
    response = trainer_api.post(T, training_payload(profession=other.pk), format="json")
    assert response.status_code == 400 and "profession" in response.data["fields"]


def test_only_owner_edits(trainer_api, other_trainer_api, draft_training, learner_api):
    url = f"{T}{draft_training['id']}/"
    assert (
        trainer_api.patch(url, {"title": "Couture avancée pour tous"}, format="json").data["title"]
        == "Couture avancée pour tous"
    )
    assert other_trainer_api.patch(url, {"title": "Piratage"}, format="json").status_code == 404
    assert learner_api.patch(url, {"title": "Piratage"}, format="json").status_code == 404
    assert APIClient().patch(url, {"title": "Piratage"}, format="json").status_code in (401, 403)
    assert Training.objects.get().title == "Couture avancée pour tous"


# --- Publication ------------------------------------------------------------
def test_incomplete_training_cannot_be_published(trainer_api, training_payload):
    created = trainer_api.post(
        T, training_payload(program="", capacity=0, address="", objectives=""), format="json"
    ).data
    response = trainer_api.post(f"{T}{created['id']}/publish/")
    assert response.status_code == 400
    assert {"program", "capacity", "address", "objectives"} <= set(response.data["fields"])
    assert Training.objects.get().status == "DRAFT"
    assert set(created["publication_errors"]) >= {"program", "capacity"}


def test_start_date_in_the_past_blocks_publication(trainer_api, training_payload):
    today = timezone.localdate()
    created = trainer_api.post(
        T,
        training_payload(start_date=(today - timedelta(days=3)).isoformat(), end_date=today.isoformat()),
        format="json",
    ).data
    assert "start_date" in trainer_api.post(f"{T}{created['id']}/publish/").data["fields"]


def test_publish_suspend_archive_lifecycle(trainer_api, draft_training):
    url = f"{T}{draft_training['id']}/"
    published = trainer_api.post(url + "publish/")
    assert published.status_code == 200 and published.data["status"] == "PUBLISHED" and published.data["published_at"]
    assert trainer_api.post(url + "publish/").status_code == 400  # déjà publiée
    assert trainer_api.post(url + "suspend/").data["status"] == "DRAFT"
    assert trainer_api.post(url + "publish/").data["status"] == "PUBLISHED"
    assert trainer_api.post(url + "archive/").status_code == 400  # publiée : annuler d'abord
    assert (
        trainer_api.post(url + "cancel/", {"reason": "Manque d'inscrits"}, format="json").data["status"] == "CANCELLED"
    )
    assert trainer_api.post(url + "archive/").data["status"] == "ARCHIVED"
    assert trainer_api.patch(url, {"title": "Trop tard pour modifier"}, format="json").status_code == 400


def test_approval_workflow(settings, trainer_api, draft_training, make_user):
    settings.TRAINING_REQUIRE_APPROVAL = True
    pending = trainer_api.post(f"{T}{draft_training['id']}/publish/")
    assert pending.data["status"] == "PENDING_REVIEW"
    assert APIClient().get(T).data["count"] == 0  # pas encore au catalogue
    training = Training.objects.get()
    services.approve(training, make_user(is_staff=True, is_superuser=True))
    training.refresh_from_db()
    assert training.status == "PUBLISHED" and APIClient().get(T).data["count"] == 1


def test_delete_only_unreferenced_drafts(trainer_api, training_payload, published_training):
    second = trainer_api.post(T, training_payload(title="Brouillon à supprimer"), format="json")
    assert second.status_code == 201
    assert trainer_api.delete(f"{T}{second.data['id']}/").status_code == 204
    assert trainer_api.delete(f"{T}{published_training['id']}/").status_code == 400  # publiée : annuler ou archiver


# --- Catalogue public -------------------------------------------------------
def test_catalog_shows_only_published(api_client, trainer_api, draft_training):
    assert api_client.get(T).data["count"] == 0
    assert api_client.get(f"{T}{draft_training['id']}/").status_code == 404  # brouillon invisible
    trainer_api.post(f"{T}{draft_training['id']}/publish/")
    listing = api_client.get(T).data
    assert listing["count"] == 1 and listing["results"][0]["seats_left"] == 2
    detail = api_client.get(f"{T}{draft_training['id']}/")
    assert detail.status_code == 200 and detail.data["program"] and "phone" not in str(detail.data)
    assert detail.data["my_application"] is None and detail.data["apply_blocked_reason"] is None


def test_catalog_filters(api_client, trainer_api, training_payload, professions, skills):
    region = Location.objects.get(code="TG-M")
    other_region = Location.objects.get(code="TG-K")

    def publish(**overrides):
        created = trainer_api.post(T, training_payload(**overrides), format="json").data
        assert trainer_api.post(f"{T}{created['id']}/publish/").status_code == 200, created
        return created["id"]

    today = timezone.localdate()
    sewing = publish(location=region.pk, price=0, level="BEGINNER")
    masonry = publish(
        title="Maçonnerie et construction de murs",
        category=professions["macon"].category_id,
        profession=professions["macon"].pk,
        skills=[],
        level="ADVANCED",
        modality="HYBRID",
        training_type="APPRENTICESHIP",
        price=80000,
        location=other_region.pk,
        start_date=(today + timedelta(days=40)).isoformat(),
        end_date=(today + timedelta(days=100)).isoformat(),
    )
    welding = publish(
        title="Soudure à l'arc électrique",
        category=professions["soudeur"].category_id,
        profession=professions["soudeur"].pk,
        skills=[],
        level="INTERMEDIATE",
        modality="ONLINE",
        address="",
        price=40000,
    )

    def ids(query=""):
        return {r["id"] for r in api_client.get(f"{T}{query}").data["results"]}

    assert ids() == {sewing, masonry, welding}
    assert ids("?q=maconnerie") == {masonry}  # accents ignorés
    assert ids("?q=couture") == {sewing}
    assert ids("?q=Kossi") == {sewing, masonry, welding}  # nom du formateur
    assert ids(f"?category={professions['macon'].category_id}") == {masonry}
    assert ids(f"?profession={professions['soudeur'].pk}") == {welding}
    assert ids(f"?skill={skills[0].pk}") == {sewing}
    assert ids("?q=assemblage") == {sewing}  # recherche par compétence enseignée
    assert ids("?level=ADVANCED") == {masonry}
    assert ids("?modality=ONLINE") == {welding}
    assert ids("?training_type=APPRENTICESHIP") == {masonry}
    assert ids("?free=true") == {sewing}
    assert ids("?price_min=30000&price_max=50000") == {welding}
    assert ids(f"?region={region.pk}") == {sewing}
    assert ids(f"?start_after={(today + timedelta(days=30)).isoformat()}") == {masonry}
    assert ids("?level=ADVANCED&modality=HYBRID&free=false") == {masonry}  # filtres combinables
    assert ids("?q=zzz") == set()
    assert api_client.get(f"{T}?price_min=abc&level=NOPE").status_code == 200  # paramètres invalides ignorés
    order = [r["id"] for r in api_client.get(f"{T}?ordering=price_desc").data["results"]]
    assert order == [masonry, welding, sewing]
    assert api_client.get(f"{T}?page_size=2").data["next"]  # pagination


def test_full_training_is_flagged_and_closed(api_client, trainer_api, published_training, make_learner, apply):
    for _ in range(2):
        learner = make_learner()
        application = apply(learner, published_training["id"]).data
        assert (
            trainer_api.post(
                f"/api/v1/training-applications/{application['id']}/accept/", {}, format="json"
            ).status_code
            == 200
        )
    detail = api_client.get(f"{T}{published_training['id']}/").data
    assert detail["status"] == "FULL" and detail["seats_left"] == 0
    assert detail["apply_blocked_reason"] == "Cette formation est complète."
    refused = apply(make_learner(), published_training["id"])
    assert refused.status_code == 400 and refused.data["code"] == "training_full"


def test_categories_come_from_the_admin_referential(api_client, published_training):
    categories = api_client.get(T + "categories/").data
    assert len(categories) >= 10  # catégories administrables, jamais codées en dur côté frontend
    assert next(c for c in categories if c["id"] == published_training["category"]["id"])["open_trainings"] == 1


def test_date_change_notifies_applicants(trainer_api, published_training, learner_api, apply):
    from apps.notifications.models import Notification

    apply(learner_api, published_training["id"])
    new_start = (timezone.localdate() + timedelta(days=30)).isoformat()
    response = trainer_api.patch(
        f"{T}{published_training['id']}/",
        {"start_date": new_start, "end_date": (timezone.localdate() + timedelta(days=90)).isoformat()},
        format="json",
    )
    assert response.status_code == 200
    assert Notification.objects.filter(user=learner_api.user, title="Changement de date").count() == 1


def test_in_progress_training_allows_only_light_edits(trainer_api, running_training):
    url = f"{T}{running_training['training_id']}/"
    assert trainer_api.patch(url, {"program": "Programme précisé en cours de route."}, format="json").status_code == 200
    assert trainer_api.patch(url, {"price": 1}, format="json").status_code == 400
    assert trainer_api.patch(url, {"capacity": 1}, format="json").status_code == 400


def test_report_training(api_client, learner_api, published_training):
    url = f"{T}{published_training['id']}/report/"
    assert api_client.post(url, {"reason": "FRAUD"}, format="json").status_code == 401
    assert (
        learner_api.post(
            url, {"reason": "FRAUD", "details": "Demande de paiement hors plateforme"}, format="json"
        ).status_code
        == 201
    )
    assert learner_api.post(url, {"reason": "FRAUD"}, format="json").status_code == 409
    assert learner_api.post(url, {"reason": "NOPE"}, format="json").status_code == 400


def test_cover_image_upload(trainer_api, draft_training, other_trainer_api):
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "green").save(buffer, "PNG")
    upload = SimpleUploadedFile("c.png", buffer.getvalue(), "image/png")
    url = f"{T}{draft_training['id']}/image/"
    response = trainer_api.post(url, {"file": upload}, format="multipart")
    assert response.status_code == 200 and response.data["cover_image"].endswith(".webp")
    fake = SimpleUploadedFile("x.png", b"not an image", "image/png")
    assert trainer_api.post(url, {"file": fake}, format="multipart").status_code == 400
    again = SimpleUploadedFile("c.png", buffer.getvalue(), "image/png")
    assert other_trainer_api.post(url, {"file": again}, format="multipart").status_code == 404
