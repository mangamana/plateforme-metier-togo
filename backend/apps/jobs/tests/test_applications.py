from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.jobs.models import JobApplication, Opportunity
from apps.messaging.models import Conversation
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db
JOBS = "/api/v1/jobs/"
A = "/api/v1/job-applications/"

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def decide(api, application_id, decision, message=""):
    return api.post(f"{A}{application_id}/{decision}/", {"message": message}, format="json")


# --- Candidater -------------------------------------------------------------
def test_candidate_applies_and_recruiter_is_notified(api_client, recruiter_api, candidate_api, published_job, apply):
    assert apply(api_client, published_job["id"]).status_code == 401
    response = apply(candidate_api, published_job["id"])
    assert response.status_code == 201, response.content
    assert response.data["status"] == "SENT" and response.data["allowed_actions"] == ["withdraw"]
    assert "recruiter_note" not in response.data  # note interne jamais exposée au candidat
    note = Notification.objects.get(user=recruiter_api.user, type="JOB_APPLICATION")
    assert note.target_url.endswith("/candidatures") and "Kodjo Candidat" in note.body
    assert candidate_api.get(f"{JOBS}{published_job['id']}/").data["my_application"]["status"] == "SENT"
    assert candidate_api.get(A).data["count"] == 1


def test_no_duplicate_applications(candidate_api, published_job, apply):
    assert apply(candidate_api, published_job["id"]).status_code == 201
    duplicate = apply(candidate_api, published_job["id"])
    assert duplicate.status_code == 409 and duplicate.data["code"] == "application_exists"
    assert JobApplication.objects.count() == 1


def test_who_can_apply(recruiter_api, make_user, published_job, apply):
    from apps.jobs.tests.conftest import as_user

    refused = apply(recruiter_api, published_job["id"])  # pas à sa propre offre
    assert refused.status_code == 403 and refused.data["code"] == "own_offer"
    unverified = as_user(make_user, (), phone_verified=False)
    assert apply(unverified, published_job["id"]).data["code"] == "phone_not_verified"
    assert not JobApplication.objects.exists()


def test_cannot_apply_to_closed_offers(recruiter_api, candidate_api, published_job, job_payload, apply):
    Opportunity.objects.update(application_deadline=timezone.localdate() - timedelta(days=1))
    closed = apply(candidate_api, published_job["id"])
    assert closed.status_code == 400 and closed.data["code"] == "applications_closed"
    Opportunity.objects.update(application_deadline=None)
    recruiter_api.post(f"{JOBS}{published_job['id']}/suspend/")
    assert apply(candidate_api, published_job["id"]).status_code == 404  # suspendue : introuvable pour le public
    recruiter_api.post(f"{JOBS}{published_job['id']}/resume/")
    recruiter_api.post(f"{JOBS}{published_job['id']}/fill/")
    assert apply(candidate_api, published_job["id"]).status_code == 400


def test_cv_is_validated_and_private(recruiter_api, other_recruiter_api, candidate_api, make_candidate, published_job):
    url = f"{JOBS}{published_job['id']}/applications/"
    bad = SimpleUploadedFile("cv.exe", b"MZ\x90", "application/octet-stream")
    assert candidate_api.post(url, {"message": "Bonjour à tous", "cv": bad}, format="multipart").status_code == 400
    fake = SimpleUploadedFile("cv.pdf", b"not a pdf at all", "application/pdf")
    assert candidate_api.post(url, {"message": "Bonjour à tous", "cv": fake}, format="multipart").status_code == 400
    big = SimpleUploadedFile("cv.pdf", PDF + b"0" * (11 * 1024 * 1024), "application/pdf")
    assert candidate_api.post(url, {"message": "Bonjour à tous", "cv": big}, format="multipart").status_code == 400
    assert not JobApplication.objects.exists()

    good = SimpleUploadedFile("mon cv.pdf", PDF, "application/pdf")
    created = candidate_api.post(url, {"message": "Bonjour à tous", "cv": good}, format="multipart")
    assert created.status_code == 201 and created.data["has_cv"] is True and created.data["cv_name"] == "mon cv.pdf"
    cv = f"{A}{created.data['id']}/cv/"
    for owner in (candidate_api, recruiter_api):
        download = owner.get(cv)
        assert download.status_code == 200 and download.headers["Cache-Control"] == "private, no-store"
        assert b"".join(download.streaming_content).startswith(b"%PDF")
    assert other_recruiter_api.get(cv).status_code == 404
    assert make_candidate().get(cv).status_code == 404
    assert APIClient().get(cv).status_code == 401


def test_withdraw_and_reapply(recruiter_api, candidate_api, published_job, apply):
    application = apply(candidate_api, published_job["id"]).data
    withdrawn = candidate_api.post(f"{A}{application['id']}/withdraw/")
    assert withdrawn.status_code == 200 and withdrawn.data["status"] == "WITHDRAWN"
    assert candidate_api.post(f"{A}{application['id']}/withdraw/").status_code == 400
    assert Notification.objects.filter(user=recruiter_api.user, title="Candidature retirée").exists()
    again = apply(candidate_api, published_job["id"], message="Finalement, je souhaite postuler à nouveau.")
    assert again.status_code == 201 and again.data["id"] == application["id"] and again.data["status"] == "SENT"
    assert JobApplication.objects.count() == 1


def test_cannot_withdraw_after_acceptance_or_by_others(
    recruiter_api, candidate_api, make_candidate, published_job, apply
):
    application = apply(candidate_api, published_job["id"]).data
    assert make_candidate().post(f"{A}{application['id']}/withdraw/").status_code == 404
    assert recruiter_api.post(f"{A}{application['id']}/withdraw/").status_code == 404
    decide(recruiter_api, application["id"], "shortlist")
    decide(recruiter_api, application["id"], "accept")
    assert candidate_api.post(f"{A}{application['id']}/withdraw/").status_code == 400


# --- Décisions du recruteur -------------------------------------------------
def test_status_changes_and_notifications(recruiter_api, candidate_api, published_job, apply):
    application = apply(candidate_api, published_job["id"]).data
    manager_view = recruiter_api.get(f"{JOBS}{published_job['id']}/applications/").data[0]
    assert manager_view["applicant"]["phone_number"] is None  # pas de téléphone avant acceptation
    assert {"review", "shortlist", "reject"} <= set(manager_view["allowed_actions"])
    assert decide(recruiter_api, application["id"], "review").data["status"] == "UNDER_REVIEW"
    assert decide(recruiter_api, application["id"], "shortlist", "Profil intéressant").data["status"] == "SHORTLISTED"
    accepted = decide(recruiter_api, application["id"], "accept", "Bienvenue dans l'équipe")
    assert accepted.status_code == 200 and accepted.data["status"] == "ACCEPTED"
    assert accepted.data["applicant"]["phone_number"] == candidate_api.user.phone_number
    last = Notification.objects.filter(user=candidate_api.user, type="JOB_STATUS").latest("id")
    assert last.title == "Candidature acceptée" and "Bienvenue" in last.body
    mine = candidate_api.get(A).data["results"][0]
    assert mine["status"] == "ACCEPTED" and mine["decision_message"] == "Bienvenue dans l'équipe"
    assert decide(recruiter_api, application["id"], "review").status_code == 400  # transition impossible


def test_invalid_transitions(recruiter_api, candidate_api, published_job, apply):
    application = apply(candidate_api, published_job["id"]).data
    decide(recruiter_api, application["id"], "reject")
    assert decide(recruiter_api, application["id"], "accept").status_code == 400
    assert decide(recruiter_api, application["id"], "review").status_code == 400
    assert apply(candidate_api, published_job["id"]).status_code == 409  # un refus est définitif


def test_positions_are_respected_and_offer_is_filled(recruiter_api, make_candidate, published_job, apply):
    first, second = make_candidate(), make_candidate()
    one, two = apply(first, published_job["id"]).data, apply(second, published_job["id"]).data
    for application in (one, two):
        decide(recruiter_api, application["id"], "shortlist")
    assert decide(recruiter_api, one["id"], "accept").status_code == 200
    assert Opportunity.objects.get().status == "FILLED"  # 1 poste, 1 accepté
    full = decide(recruiter_api, two["id"], "accept")
    assert full.status_code == 409 and full.data["code"] == "positions_filled"
    assert decide(recruiter_api, two["id"], "reject").status_code == 200  # les autres candidatures restent traitables


def test_private_note_never_reaches_the_candidate(recruiter_api, candidate_api, published_job, apply):
    application = apply(candidate_api, published_job["id"]).data
    url = f"{A}{application['id']}/note/"
    assert recruiter_api.patch(url, {"recruiter_note": "Salaire élevé, à négocier"}, format="json").status_code == 200
    assert candidate_api.patch(url, {"recruiter_note": "triche"}, format="json").status_code == 404
    assert "Salaire" not in str(candidate_api.get(f"{A}{application['id']}/").data)
    assert recruiter_api.get(f"{A}{application['id']}/").data["recruiter_note"].startswith("Salaire")


def test_applications_are_private(
    other_recruiter_api, make_candidate, recruiter_api, candidate_api, published_job, apply
):
    application = apply(candidate_api, published_job["id"]).data
    for outsider in (other_recruiter_api, make_candidate()):
        assert outsider.get(f"{A}{application['id']}/").status_code == 404
        assert decide(outsider, application["id"], "accept").status_code == 404
        assert outsider.get(f"{JOBS}{published_job['id']}/applications/").status_code == 404
    assert make_candidate().get(A).data["count"] == 0
    assert (
        decide(candidate_api, application["id"], "accept").status_code == 404
    )  # le candidat ne se décide pas lui-même
    assert JobApplication.objects.get().status == "SENT"


def test_recruiter_filters_applications(recruiter_api, make_candidate, published_job, apply):
    one = apply(make_candidate(first_name="Ama", last_name="Mensah"), published_job["id"]).data
    apply(make_candidate(first_name="Yao", last_name="Kodjo"), published_job["id"])
    decide(recruiter_api, one["id"], "shortlist")
    url = f"{JOBS}{published_job['id']}/applications/"
    assert len(recruiter_api.get(url).data) == 2
    assert [a["id"] for a in recruiter_api.get(url + "?status=SHORTLISTED").data] == [one["id"]]
    assert [a["id"] for a in recruiter_api.get(url + "?q=mensah").data] == [one["id"]]


def test_mission_applications_have_their_own_endpoint(
    candidate_api, make_candidate, published_mission, published_job, apply
):
    worker = make_candidate()
    apply(worker, published_mission["id"], "/api/v1/missions/")
    apply(worker, published_job["id"])
    assert worker.get("/api/v1/mission-applications/").data["count"] == 1
    assert worker.get("/api/v1/job-applications/").data["count"] == 1


# --- Messagerie réutilisée --------------------------------------------------
def test_conversation_between_recruiter_and_candidate(
    recruiter_api, candidate_api, make_candidate, published_job, apply
):
    application = apply(candidate_api, published_job["id"]).data
    start = recruiter_api.post("/api/v1/conversations/", {"job_application": application["id"]}, format="json")
    assert start.status_code == 201, start.content
    assert (
        start.data["request"]["kind"] == "job_application" and start.data["request"]["title"] == published_job["title"]
    )
    again = candidate_api.post("/api/v1/conversations/", {"job_application": application["id"]}, format="json")
    assert again.status_code == 200 and again.data["id"] == start.data["id"]  # une seule conversation par paire
    sent = recruiter_api.post(
        f"/api/v1/conversations/{start.data['id']}/messages/", {"body": "Pouvez-vous venir lundi ?"}, format="json"
    )
    assert sent.status_code == 201
    assert candidate_api.get("/api/v1/messages/unread-count/").data["count"] == 1
    assert candidate_api.get(f"{A}{application['id']}/").data["conversation_id"] == start.data["id"]
    # un tiers n'accède ni à la conversation ni à la candidature
    stranger = make_candidate()
    assert stranger.get(f"/api/v1/conversations/{start.data['id']}/").status_code == 404
    assert (
        stranger.post("/api/v1/conversations/", {"job_application": application["id"]}, format="json").status_code
        == 404
    )
    assert Conversation.objects.count() == 1


def test_conversation_rules(recruiter_api, candidate_api, published_job, apply):
    application = apply(candidate_api, published_job["id"]).data
    both = candidate_api.post(
        "/api/v1/conversations/", {"job_application": application["id"], "request": application["id"]}, format="json"
    )
    assert both.status_code == 400
    assert candidate_api.post("/api/v1/conversations/", {}, format="json").status_code == 400
    candidate_api.post(f"{A}{application['id']}/withdraw/")
    refused = recruiter_api.post("/api/v1/conversations/", {"job_application": application["id"]}, format="json")
    assert refused.status_code == 403 and refused.data["code"] == "application_withdrawn"
