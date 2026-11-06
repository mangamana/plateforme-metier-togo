import pytest
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.organizations.models import OrganizationMember

pytestmark = pytest.mark.django_db
T = "/api/v1/trainings/"
C = "/api/v1/training-centers/"


def test_center_publishes_trainings_under_its_name(make_center, training_payload, api_client):
    center = make_center()
    created = center.post(T, training_payload(as_center=True), format="json")
    assert created.status_code == 201, created.content
    assert created.data["provider"]["kind"] == "center" and created.data["provider"]["name"] == "Centre Kara Métiers"
    center.post(f"{T}{created.data['id']}/publish/")
    listing = api_client.get(C).data["results"]
    assert listing[0]["slug"] == "centre-kara-metiers" and listing[0]["open_trainings"] == 1
    detail = api_client.get(f"{C}centre-kara-metiers/").data
    assert detail["organization_name"] == "Centre Kara Métiers" and "owner" not in detail
    assert [r["id"] for r in api_client.get(f"{T}?organization=centre-kara-metiers").data["results"]] == [
        created.data["id"]
    ]
    assert api_client.get(f"{C}inconnu/").status_code == 404


def test_center_creation_requires_role_and_organization(make_user, trainer_api, training_payload):
    assert trainer_api.post(T, training_payload(as_center=True), format="json").status_code == 403  # pas de rôle Centre


def test_center_role_without_organization(make_user, training_payload):
    from apps.training.tests.conftest import as_user

    api = as_user(make_user, ("TRAINING_CENTER",))
    response = api.post(T, training_payload(as_center=True), format="json")
    assert response.status_code == 400 and "organization" in response.data["fields"]


def test_center_dashboard_and_stats(make_center, training_payload, make_learner, apply):
    center = make_center()
    created = center.post(T, training_payload(as_center=True), format="json").data
    center.post(f"{T}{created['id']}/publish/")
    learner = make_learner()
    apply(learner, created["id"])
    me = center.get(C + "me/").data
    assert me["stats"]["published_trainings"] == 1 and me["stats"]["pending_applications"] == 1
    assert me["stats"]["accepted_learners"] == 0 and me["center"]["organization_name"] == "Centre Kara Métiers"
    assert learner.get(C + "me/").status_code == 403


def test_invitation_flow_and_trainer_assignment(make_center, make_user, training_payload):
    from apps.training.tests.conftest import as_user

    center = make_center()
    trainer = as_user(make_user, ("TRAINER",), first_name="Afi", last_name="Lawson")
    unknown = center.post(C + "me/trainers/", {"phone_number": "+22899999999"}, format="json")
    known = center.post(C + "me/trainers/", {"phone_number": trainer.user.phone_number}, format="json")
    assert unknown.status_code == known.status_code == 202 and unknown.data == known.data  # aucune fuite d'existence
    assert Notification.objects.filter(user=trainer.user, title="Invitation d'un centre de formation").count() == 1
    member = OrganizationMember.objects.get()
    assert member.status == "INVITED"
    # tant que l'invitation n'est pas acceptée, il ne peut pas être affecté
    refused = center.post(T, training_payload(as_center=True, trainer=str(trainer.user.pk)), format="json")
    assert refused.status_code == 400 and "trainer" in refused.data["fields"]
    assert trainer.post(f"/api/v1/training-invitations/{member.pk}/accept/").status_code == 200
    created = center.post(T, training_payload(as_center=True, trainer=str(trainer.user.pk)), format="json")
    assert created.status_code == 201 and created.data["trainer"]["name"] == "Afi L."
    # le formateur gère la formation (candidatures) mais ne la publie pas à la place du centre
    own = trainer.get(T + "mine/").data["results"]
    assert [t["id"] for t in own] == [created.data["id"]]
    assert trainer.post(f"{T}{created.data['id']}/publish/").status_code == 403
    assert trainer.get(f"{T}{created.data['id']}/applications/").status_code == 200
    # on ne retire pas un formateur qui anime une formation active
    center.post(f"{T}{created.data['id']}/publish/")
    assert center.delete(f"{C}me/trainers/{member.pk}/").status_code == 400


def test_invitation_privacy(make_center, make_user, make_learner):
    from apps.training.tests.conftest import as_user

    center = make_center()
    trainer = as_user(make_user, ("TRAINER",))
    center.post(C + "me/trainers/", {"phone_number": trainer.user.phone_number}, format="json")
    member = OrganizationMember.objects.get()
    assert make_learner().post(f"/api/v1/training-invitations/{member.pk}/accept/").status_code == 404
    assert center.post(f"/api/v1/training-invitations/{member.pk}/accept/").status_code == 404
    assert trainer.post(f"/api/v1/training-invitations/{member.pk}/decline/").data["status"] == "DECLINED"
    # un utilisateur sans rôle Formateur n'est jamais invité (réponse identique)
    plain = make_learner()
    center.post(C + "me/trainers/", {"phone_number": plain.user.phone_number}, format="json")
    assert OrganizationMember.objects.count() == 1


def test_public_trainer_page(api_client, trainer_api, published_training):
    page = api_client.get(f"/api/v1/trainers/{trainer_api.user.pk}/")
    assert page.status_code == 200
    assert page.data["name"] == "Kossi A." and [t["id"] for t in page.data["trainings"]] == [published_training["id"]]
    assert "phone" not in str(page.data) and "Agbeko" not in str(page.data)
    assert api_client.get("/api/v1/trainers/00000000-0000-0000-0000-000000000000/").status_code == 404


def test_trainer_stats(trainer_api, published_training, make_learner, apply):
    learner = make_learner()
    application = apply(learner, published_training["id"]).data
    stats = trainer_api.get(T + "mine/stats/").data
    assert stats["published_trainings"] == 1 and stats["applications"] == 1 and stats["pending_applications"] == 1
    trainer_api.post(f"/api/v1/training-applications/{application['id']}/accept/", {}, format="json")
    stats = trainer_api.get(T + "mine/stats/").data
    assert stats["accepted_learners"] == 1 and stats["pending_applications"] == 0
    trainer_api.post(f"{T}{published_training['id']}/start/")
    trainer_api.post(f"{T}{published_training['id']}/complete/")
    assert trainer_api.get(T + "mine/stats/").data["completed_trainings"] == 1
    assert learner.get(T + "mine/stats/").status_code == 403
    assert APIClient().get(T + "mine/stats/").status_code == 401
