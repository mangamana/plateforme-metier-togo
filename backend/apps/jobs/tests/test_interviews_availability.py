from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.jobs.models import Interview
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db
JOBS = "/api/v1/jobs/"
A = "/api/v1/job-applications/"
INTERVIEWS = "/api/v1/interviews/"


def when(days=3):
    return (timezone.now() + timedelta(days=days)).isoformat()


@pytest.fixture
def application(recruiter_api, candidate_api, published_job, apply):
    created = apply(candidate_api, published_job["id"]).data
    recruiter_api.post(f"{A}{created['id']}/shortlist/", {}, format="json")
    return created


def propose(api, application_id, **overrides):
    data = {
        "application": application_id,
        "scheduled_at": when(),
        "mode": "IN_PERSON",
        "location_or_link": "Atelier, Kara",
        "message": "Merci de venir avec vos réalisations.",
    }
    data.update(overrides)
    return api.post(INTERVIEWS, data, format="json")


# --- Entretiens -------------------------------------------------------------
def test_recruiter_proposes_an_interview(recruiter_api, candidate_api, application):
    response = propose(recruiter_api, application["id"], duration_minutes=45)
    assert response.status_code == 201, response.content
    assert (
        response.data["status"] == "PROPOSED"
        and response.data["mode"] == "IN_PERSON"
        and response.data["allowed_actions"] == ["cancel"]
    )
    assert candidate_api.get(f"{A}{application['id']}/").data["status"] == "INTERVIEW_PROPOSED"
    note = Notification.objects.get(user=candidate_api.user, type="JOB_INTERVIEW")
    assert note.title == "Entretien proposé" and note.target_url == "/espace-candidat/entretiens"
    mine = candidate_api.get(INTERVIEWS).data["results"]
    assert len(mine) == 1 and mine[0]["allowed_actions"] == ["accept", "decline", "change"]
    assert mine[0]["context"]["opportunity_title"] == "Menuisier qualifié pour atelier"
    assert recruiter_api.get(INTERVIEWS + "?role=recruiter").data["count"] == 1
    assert recruiter_api.get(INTERVIEWS).data["count"] == 0  # par défaut : mes entretiens de candidat


@pytest.mark.parametrize(
    "override",
    [
        {"scheduled_at": (timezone.now() - timedelta(days=1)).isoformat()},
        {"mode": "IN_PERSON", "location_or_link": ""},
        {"mode": "SKYPE"},
        {"duration_minutes": 1},
    ],
)
def test_interview_validation(recruiter_api, application, override):
    assert propose(recruiter_api, application["id"], **override).status_code == 400
    assert not Interview.objects.exists()


def test_phone_interview_needs_no_location(recruiter_api, application):
    assert propose(recruiter_api, application["id"], mode="PHONE", location_or_link="").status_code == 201


def test_only_the_recruiter_proposes(candidate_api, other_recruiter_api, make_candidate, application):
    for outsider in (candidate_api, other_recruiter_api, make_candidate()):
        assert propose(outsider, application["id"]).status_code == 404
    assert APIClient().post(INTERVIEWS, {}, format="json").status_code == 401
    assert not Interview.objects.exists()


def test_candidate_answers(recruiter_api, candidate_api, application):
    interview = propose(recruiter_api, application["id"]).data
    url = f"{INTERVIEWS}{interview['id']}/respond/"
    no_message = candidate_api.post(url, {"action": "change"}, format="json")
    assert no_message.status_code == 400 and "message" in no_message.data["fields"]
    assert candidate_api.post(url, {"action": "bizarre"}, format="json").status_code == 400
    changed = candidate_api.post(
        url, {"action": "change", "message": "Plutôt mardi après-midi, si possible."}, format="json"
    )
    assert changed.status_code == 200 and changed.data["status"] == "CHANGE_REQUESTED"
    assert Notification.objects.filter(
        user=recruiter_api.user, type="JOB_INTERVIEW", body__contains="modification"
    ).exists()
    assert (
        candidate_api.post(url, {"action": "accept"}, format="json").status_code == 400
    )  # il n'attend plus de réponse

    # nouvelle proposition du recruteur : remplace la précédente, le candidat accepte
    second = propose(recruiter_api, application["id"], scheduled_at=when(5)).data
    assert Interview.objects.get(pk=interview["id"]).status == "CANCELLED"
    accepted = candidate_api.post(f"{INTERVIEWS}{second['id']}/respond/", {"action": "accept"}, format="json")
    assert accepted.data["status"] == "ACCEPTED"
    assert Notification.objects.filter(user=recruiter_api.user, body__contains="accepté l'entretien").exists()


def test_candidate_can_decline(recruiter_api, candidate_api, application):
    interview = propose(recruiter_api, application["id"]).data
    declined = candidate_api.post(
        f"{INTERVIEWS}{interview['id']}/respond/", {"action": "decline", "message": "Indisponible"}, format="json"
    )
    assert declined.data["status"] == "DECLINED" and declined.data["candidate_message"] == "Indisponible"


def test_interview_privacy(recruiter_api, other_recruiter_api, candidate_api, make_candidate, application):
    interview = propose(recruiter_api, application["id"]).data
    url = f"{INTERVIEWS}{interview['id']}/"
    for outsider in (other_recruiter_api, make_candidate()):
        assert outsider.post(url + "respond/", {"action": "accept"}, format="json").status_code == 404
        assert outsider.post(url + "cancel/").status_code == 404
        assert outsider.get(INTERVIEWS).data["count"] == 0
    assert candidate_api.post(url + "cancel/").status_code == 404  # le candidat annule en refusant, pas en annulant
    assert recruiter_api.post(url + "respond/", {"action": "accept"}, format="json").status_code == 404


def test_cancel_returns_to_shortlist(recruiter_api, candidate_api, application):
    interview = propose(recruiter_api, application["id"]).data
    cancelled = recruiter_api.post(f"{INTERVIEWS}{interview['id']}/cancel/")
    assert cancelled.status_code == 200 and cancelled.data["status"] == "CANCELLED"
    assert candidate_api.get(f"{A}{application['id']}/").data["status"] == "SHORTLISTED"
    assert Notification.objects.filter(user=candidate_api.user, title="Entretien annulé").exists()
    assert recruiter_api.post(f"{INTERVIEWS}{interview['id']}/cancel/").status_code == 400


def test_withdrawal_cancels_open_interviews(recruiter_api, candidate_api, application):
    interview = propose(recruiter_api, application["id"]).data
    candidate_api.post(f"{A}{application['id']}/withdraw/")
    assert Interview.objects.get(pk=interview["id"]).status == "CANCELLED"
    assert propose(recruiter_api, application["id"]).status_code == 400  # candidature retirée


# --- Disponibilité ----------------------------------------------------------
def make_published_pro(make_pro, **user_kwargs):
    return make_pro("couturier", **user_kwargs)


def test_availability_statuses(make_pro):
    pro = make_pro("couturier")
    url = "/api/v1/availability/"
    assert pro.get(url).data["availability_status"] == "AVAILABLE"
    part_time = pro.put(
        url, {"availability_status": "PART_TIME", "availability_message": "Soirs et week-ends"}, format="json"
    )
    assert part_time.status_code == 200 and part_time.data["availability_status"] == "PART_TIME"
    assert pro.profile.__class__.objects.get(pk=pro.profile.pk).is_available is True
    missions = pro.put(url, {"availability_status": "MISSIONS_ONLY"}, format="json")
    assert missions.status_code == 200
    unavailable = pro.put(url, {"availability_status": "UNAVAILABLE"}, format="json")
    assert unavailable.status_code == 200 and pro.profile.__class__.objects.get(pk=pro.profile.pk).is_available is False


def test_availability_from_a_date(make_pro):
    pro = make_pro("couturier")
    url = "/api/v1/availability/"
    assert pro.put(url, {"availability_status": "FROM_DATE"}, format="json").status_code == 400  # date obligatoire
    past = pro.put(url, {"availability_status": "FROM_DATE", "available_from": "2020-01-01"}, format="json")
    assert past.status_code == 400 and "available_from" in past.data["fields"]
    later = (timezone.localdate() + timedelta(days=20)).isoformat()
    ok = pro.put(url, {"availability_status": "FROM_DATE", "available_from": later}, format="json")
    assert ok.status_code == 200 and ok.data["available_from"] == later
    # la date est effacée dès que le statut change
    assert (
        pro.put(url, {"availability_status": "AVAILABLE", "available_from": later}, format="json").data[
            "available_from"
        ]
        is None
    )


def test_availability_requires_a_professional_profile(candidate_api, api_client):
    assert api_client.get("/api/v1/availability/").status_code == 401
    assert candidate_api.get("/api/v1/availability/").status_code in (403, 404)


def test_recruiters_search_available_professionals(recruiter_api, candidate_api, make_pro, professions):
    ready, part_time, later, off = (make_pro("couturier") for _ in range(4))
    make_pro("couturier", publish=False)  # brouillon : jamais proposé aux recruteurs
    later_date = (timezone.localdate() + timedelta(days=10)).isoformat()
    part_time.put("/api/v1/availability/", {"availability_status": "PART_TIME"}, format="json")
    later.put(
        "/api/v1/availability/", {"availability_status": "FROM_DATE", "available_from": later_date}, format="json"
    )
    off.put("/api/v1/availability/", {"availability_status": "UNAVAILABLE"}, format="json")
    url = "/api/v1/availability/professionals/"

    def slugs(query=""):
        return {p["slug"] for p in recruiter_api.get(url + query).data["results"]}

    assert slugs() == {
        ready.profile.slug,
        part_time.profile.slug,
        later.profile.slug,
        off.profile.slug,
    }  # brouillon exclu
    assert slugs("?availability=AVAILABLE") == {ready.profile.slug}
    assert slugs("?availability=AVAILABLE,PART_TIME") == {ready.profile.slug, part_time.profile.slug}
    assert slugs(f"?available_by={timezone.localdate().isoformat()}") == {ready.profile.slug, part_time.profile.slug}
    assert slugs(f"?available_by={later_date}") == {ready.profile.slug, part_time.profile.slug, later.profile.slug}
    assert slugs(f"?profession={professions['soudeur'].pk}") == set()
    first = recruiter_api.get(url).data["results"][0]
    assert set(first) == {"slug", "name", "title", "profession", "location", "availability", "reputation"}
    assert "phone" not in str(first) and "email" not in str(first)
    # réservé aux recruteurs
    assert candidate_api.get(url).status_code == 403
    assert APIClient().get(url).status_code == 401
