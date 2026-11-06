from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.training.models import Training, TrainingApplication

pytestmark = pytest.mark.django_db
T = "/api/v1/trainings/"
A = "/api/v1/training-applications/"


def decide(api, application_id, decision, note=""):
    return api.post(f"{A}{application_id}/{decision}/", {"note": note}, format="json")


def test_learner_applies_and_trainer_is_notified(api_client, trainer_api, learner_api, published_training, apply):
    assert apply(api_client, published_training["id"]).status_code == 401
    response = apply(learner_api, published_training["id"])
    assert response.status_code == 201, response.content
    assert response.data["status"] == "PENDING" and response.data["allowed_actions"] == ["cancel"]
    assert response.data["training"]["title"] == published_training["title"]
    notification = Notification.objects.get(user=trainer_api.user, type="TRAINING_APPLICATION")
    assert notification.target_url.endswith("/candidatures")
    detail = learner_api.get(f"{T}{published_training['id']}/").data
    assert detail["my_application"]["status"] == "PENDING"


def test_application_validation(learner_api, published_training, apply):
    assert apply(learner_api, published_training["id"], motivation="court").status_code == 400
    assert apply(learner_api, published_training["id"], motivation="").status_code == 400
    assert not TrainingApplication.objects.exists()


def test_no_duplicate_application(learner_api, published_training, apply):
    assert apply(learner_api, published_training["id"]).status_code == 201
    duplicate = apply(learner_api, published_training["id"])
    assert duplicate.status_code == 409 and duplicate.data["code"] == "application_exists"
    assert TrainingApplication.objects.count() == 1


def test_who_can_apply(trainer_api, published_training, make_user, apply):
    no_role = APIClient()
    from conftest import login

    login(no_role, make_user().phone_number)  # simple client, sans rôle Apprenant
    refused = apply(no_role, published_training["id"])
    assert refused.status_code == 403 and refused.data["code"] == "role_required"
    unverified = APIClient()
    login(unverified, make_user(roles=("LEARNER",), phone_verified=False).phone_number)
    assert apply(unverified, published_training["id"]).data["code"] == "phone_not_verified"
    own = apply(trainer_api, published_training["id"])  # le formateur ne postule pas à sa propre formation
    assert own.status_code == 403
    assert not TrainingApplication.objects.exists()


def test_cannot_apply_to_draft_cancelled_or_closed(trainer_api, learner_api, draft_training, apply, training_payload):
    assert apply(learner_api, draft_training["id"]).status_code == 404  # brouillon invisible
    trainer_api.post(f"{T}{draft_training['id']}/publish/")
    trainer_api.post(f"{T}{draft_training['id']}/cancel/", {"reason": "test"}, format="json")
    assert apply(learner_api, draft_training["id"]).status_code == 404  # annulée : plus au catalogue
    # date limite d'inscription dépassée
    created = trainer_api.post(T, training_payload(title="Formation à date limite"), format="json").data
    trainer_api.post(f"{T}{created['id']}/publish/")
    Training.objects.filter(pk=created["id"]).update(registration_deadline=timezone.localdate() - timedelta(days=1))
    closed = apply(learner_api, created["id"])
    assert closed.status_code == 400 and closed.data["code"] == "registration_closed"


def test_cancel_then_reapply(learner_api, published_training, apply):
    application = apply(learner_api, published_training["id"]).data
    cancelled = learner_api.post(f"{A}{application['id']}/cancel/")
    assert cancelled.status_code == 200 and cancelled.data["status"] == "CANCELLED"
    assert learner_api.post(f"{A}{application['id']}/cancel/").status_code == 400
    again = apply(
        learner_api, published_training["id"], motivation="Je me réinscris car mes disponibilités ont changé."
    )
    assert again.status_code == 201 and again.data["status"] == "PENDING" and again.data["id"] == application["id"]
    assert TrainingApplication.objects.count() == 1


def test_trainer_decisions_and_learner_notifications(trainer_api, learner_api, published_training, apply):
    application = apply(learner_api, published_training["id"]).data
    manager_view = trainer_api.get(f"{T}{published_training['id']}/applications/").data[0]
    assert manager_view["learner"]["phone_number"] is None  # pas de téléphone avant acceptation
    assert "accept" in manager_view["allowed_actions"]

    assert decide(trainer_api, application["id"], "review").data["status"] == "UNDER_REVIEW"
    accepted = decide(trainer_api, application["id"], "accept", "Bienvenue !")
    assert accepted.status_code == 200 and accepted.data["status"] == "ACCEPTED"
    assert accepted.data["learner"]["phone_number"] == learner_api.user.phone_number
    notification = Notification.objects.filter(user=learner_api.user, type="TRAINING_DECISION").latest("id")
    assert notification.title == "Candidature acceptée" and "Bienvenue" in notification.body
    mine = learner_api.get(A).data["results"][0]
    assert mine["status"] == "ACCEPTED" and mine["decision_note"] == "Bienvenue !"


def test_reject_and_waitlist(trainer_api, make_learner, published_training, apply):
    first, second = make_learner(), make_learner()
    one, two = apply(first, published_training["id"]).data, apply(second, published_training["id"]).data
    assert decide(trainer_api, one["id"], "waitlist").data["status"] == "WAITLISTED"
    assert first.get(f"{A}{one['id']}/").data["waitlist_position"] == 1
    assert decide(trainer_api, two["id"], "reject", "Profil inadapté").data["status"] == "REJECTED"
    assert decide(trainer_api, two["id"], "accept").status_code == 400  # un refus est définitif
    assert (
        decide(trainer_api, one["id"], "review").status_code == 400
    )  # transition impossible depuis la liste d'attente


def test_capacity_is_enforced(trainer_api, make_learner, published_training, apply):
    learners = [make_learner() for _ in range(3)]
    ids = [apply(api, published_training["id"]).data["id"] for api in learners]
    assert decide(trainer_api, ids[0], "accept").status_code == 200
    assert decide(trainer_api, ids[1], "accept").status_code == 200
    third = decide(trainer_api, ids[2], "accept")
    assert third.status_code == 409 and third.data["code"] == "training_full"
    assert TrainingApplication.objects.filter(status="ACCEPTED").count() == 2
    assert Training.objects.get().status == "FULL"
    assert decide(trainer_api, ids[2], "waitlist").status_code == 200
    # une place se libère : la formation redevient ouverte puis le candidat en attente peut être accepté
    assert learners[0].post(f"{A}{ids[0]}/cancel/").status_code == 200
    assert Training.objects.get().status == "PUBLISHED"
    assert decide(trainer_api, ids[2], "accept").status_code == 200


def test_permissions_on_applications(
    trainer_api, other_trainer_api, learner_api, make_learner, published_training, apply
):
    application = apply(learner_api, published_training["id"]).data
    stranger = make_learner()
    # un autre apprenant ne voit pas la candidature
    assert stranger.get(f"{A}{application['id']}/").status_code == 404
    assert stranger.get(A).data["count"] == 0
    # un autre formateur ne gère pas cette formation
    assert other_trainer_api.get(f"{T}{published_training['id']}/applications/").status_code == 404
    assert decide(other_trainer_api, application["id"], "accept").status_code == 404
    # l'apprenant ne se décide pas lui-même
    assert (
        decide(learner_api, application["id"], "accept").status_code == 404
        or decide(learner_api, application["id"], "accept").status_code == 403
    )
    assert stranger.post(f"{A}{application['id']}/cancel/").status_code == 404
    assert learner_api.get(f"{T}{published_training['id']}/applications/").status_code == 404
    assert TrainingApplication.objects.get().status == "PENDING"


def test_start_closes_pending_applications(trainer_api, make_learner, published_training, apply):
    accepted_api, waiting_api = make_learner(), make_learner()
    one = apply(accepted_api, published_training["id"]).data
    two = apply(waiting_api, published_training["id"]).data
    decide(trainer_api, one["id"], "accept")
    started = trainer_api.post(f"{T}{published_training['id']}/start/")
    assert started.status_code == 200 and started.data["status"] == "IN_PROGRESS"
    leftover = waiting_api.get(f"{A}{two['id']}/").data
    assert leftover["status"] == "REJECTED" and "closes" in leftover["decision_note"]
    assert Notification.objects.filter(user=waiting_api.user, title="Candidature clôturée").exists()
    assert Notification.objects.filter(user=accepted_api.user, title="La formation démarre").exists()
    # plus de décision ni de candidature après le démarrage
    assert decide(trainer_api, two["id"], "accept").status_code == 400
    assert apply(make_learner(), published_training["id"]).status_code == 400
    assert accepted_api.post(f"{A}{one['id']}/cancel/").status_code == 400


def test_cannot_start_without_accepted_learner(trainer_api, published_training):
    response = trainer_api.post(f"{T}{published_training['id']}/start/")
    assert response.status_code == 400 and response.data["code"] == "invalid_transition"


def test_cancelling_a_training_notifies_applicants(trainer_api, learner_api, published_training, apply):
    apply(learner_api, published_training["id"])
    trainer_api.post(f"{T}{published_training['id']}/cancel/", {"reason": "Formateur indisponible"}, format="json")
    note = Notification.objects.get(user=learner_api.user, title="Formation annulée")
    assert "Formateur indisponible" in note.body


def test_trainer_remarks_are_shared_with_the_learner(trainer_api, accepted_learner):
    url = f"{A}{accepted_learner['application_id']}/remarks/"
    assert (
        trainer_api.patch(
            url, {"trainer_remarks": "Très appliquée, à renforcer sur la coupe."}, format="json"
        ).status_code
        == 200
    )
    assert (
        accepted_learner["api"]
        .get(f"{A}{accepted_learner['application_id']}/")
        .data["trainer_remarks"]
        .startswith("Très appliquée")
    )
    assert accepted_learner["api"].patch(url, {"trainer_remarks": "triche"}, format="json").status_code == 404


def test_reminder_is_sent_once(trainer_api, accepted_learner):
    from apps.training.services import send_start_reminders

    Training.objects.update(start_date=timezone.localdate() + timedelta(days=2))
    assert send_start_reminders() == 1
    assert send_start_reminders() == 0
    assert Notification.objects.filter(user=accepted_learner["api"].user, type="TRAINING_REMINDER").count() == 1
