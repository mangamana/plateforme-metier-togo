from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.jobs import services
from apps.jobs.models import Opportunity
from apps.locations.models import Location

pytestmark = pytest.mark.django_db
JOBS = "/api/v1/jobs/"
MISSIONS = "/api/v1/missions/"


# --- Création ---------------------------------------------------------------
def test_recruiter_creates_a_draft(recruiter_api, job_payload):
    response = recruiter_api.post(JOBS, job_payload(), format="json")
    assert response.status_code == 201, response.content
    data = response.data
    assert data["status"] == "DRAFT" and data["kind"] == "JOB" and data["opportunity_type"] == "FIXED_TERM"
    assert data["compensation"]["label"] == "80 000 – 120 000 FCFA par mois"
    assert "publish" in data["allowed_actions"]
    assert [o["id"] for o in recruiter_api.get(JOBS + "mine/").data["results"]] == [data["id"]]


def test_job_creation_requires_recruiter_role_but_missions_do_not(
    api_client, candidate_api, job_payload, mission_payload
):
    assert api_client.post(JOBS, job_payload(), format="json").status_code == 401
    refused = candidate_api.post(JOBS, job_payload(), format="json")
    assert refused.status_code == 403 and refused.data["code"] == "role_required"
    assert candidate_api.post(MISSIONS, mission_payload(), format="json").status_code == 201
    assert Opportunity.objects.count() == 1


def test_phone_must_be_verified(make_user, job_payload):
    from apps.jobs.tests.conftest import as_user

    api = as_user(make_user, ("RECRUITER",), phone_verified=False)
    refused = api.post(JOBS, job_payload(), format="json")
    assert refused.status_code == 403 and refused.data["code"] == "phone_not_verified"


def test_type_must_match_the_section(recruiter_api, job_payload, mission_payload):
    assert recruiter_api.post(JOBS, job_payload(opportunity_type="DAILY_MISSION"), format="json").status_code == 400
    assert recruiter_api.post(MISSIONS, mission_payload(opportunity_type="PERMANENT"), format="json").status_code == 400


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"title": "abc"}, "title"),
        ({"positions": 0}, "positions"),
        ({"compensation_min": 200000}, "compensation_max"),
        ({"end_date": "2020-01-01"}, "end_date"),
        ({"category": 99999}, "category"),
        ({"opportunity_type": "NOPE"}, "opportunity_type"),
    ],
)
def test_creation_validation(recruiter_api, job_payload, override, field):
    response = recruiter_api.post(JOBS, job_payload(**override), format="json")
    assert response.status_code == 400 and field in response.data["fields"]


def test_profession_must_match_category(recruiter_api, job_payload, professions):
    response = recruiter_api.post(JOBS, job_payload(profession=professions["couturier"].pk), format="json")
    assert response.status_code == 400 and "profession" in response.data["fields"]


def test_organization_is_attached_on_request(recruiter_api, company, job_payload):
    created = recruiter_api.post(JOBS, job_payload(as_organization=True), format="json")
    assert created.status_code == 201 and created.data["poster"] == {
        "kind": "organization",
        "name": "Atelier Kara Bois",
        "slug": "atelier-kara-bois",
        "verified": False,
    }
    assert Opportunity.objects.get().organization == company


def test_organization_required_when_requested(recruiter_api, job_payload):
    response = recruiter_api.post(JOBS, job_payload(as_organization=True), format="json")
    assert response.status_code == 400 and "organization" in response.data["fields"]


# --- Publication, clôture ---------------------------------------------------
def test_publication_lists_what_is_missing(recruiter_api, job_payload):
    created = recruiter_api.post(
        JOBS,
        job_payload(
            description="",
            end_date=None,
            locality_details="",
            compensation_min=None,
            compensation_max=None,
            compensation_period="MONTH",
        ),
        format="json",
    ).data
    response = recruiter_api.post(f"{JOBS}{created['id']}/publish/")
    assert response.status_code == 400
    assert {"description", "end_date", "location", "compensation_period"} <= set(response.data["fields"])
    assert Opportunity.objects.get().status == "DRAFT"


def test_internship_needs_an_end_date_and_shows_a_notice(recruiter_api, job_payload):
    created = recruiter_api.post(JOBS, job_payload(opportunity_type="INTERNSHIP", end_date=None), format="json").data
    assert "end_date" in recruiter_api.post(f"{JOBS}{created['id']}/publish/").data["fields"]
    assert "pas un emploi ordinaire" in created["notice"] or "ce n'est pas un emploi ordinaire" in created["notice"]
    permanent = recruiter_api.post(
        JOBS, job_payload(opportunity_type="PERMANENT", title="Comptable en poste fixe"), format="json"
    ).data
    assert permanent["notice"] == ""


def test_lifecycle(recruiter_api, job_payload):
    created = recruiter_api.post(JOBS, job_payload(), format="json").data
    url = f"{JOBS}{created['id']}/"
    assert recruiter_api.post(url + "publish/").data["status"] == "PUBLISHED"
    assert recruiter_api.post(url + "publish/").status_code == 400
    assert recruiter_api.post(url + "suspend/").data["status"] == "SUSPENDED"
    assert recruiter_api.post(url + "resume/").data["status"] == "PUBLISHED"
    assert recruiter_api.post(url + "fill/").data["status"] == "FILLED"
    assert recruiter_api.post(url + "archive/").data["status"] == "ARCHIVED"
    assert recruiter_api.patch(url, {"title": "Trop tard maintenant"}, format="json").status_code == 400


def test_cancel_notifies_applicants(recruiter_api, candidate_api, published_job, apply):
    from apps.notifications.models import Notification

    apply(candidate_api, published_job["id"])
    cancelled = recruiter_api.post(f"{JOBS}{published_job['id']}/cancel/", {"reason": "Poste supprimé"}, format="json")
    assert cancelled.data["status"] == "CANCELLED"
    note = Notification.objects.get(user=candidate_api.user, title="Offre clôturée")
    assert "Poste supprimé" in note.body


def test_approval_workflow(settings, recruiter_api, job_payload, make_user):
    settings.JOBS_REQUIRE_APPROVAL = True
    created = recruiter_api.post(JOBS, job_payload(), format="json").data
    assert recruiter_api.post(f"{JOBS}{created['id']}/publish/").data["status"] == "PENDING_REVIEW"
    assert APIClient().get(JOBS).data["count"] == 0
    services.approve(Opportunity.objects.get(), make_user(is_staff=True, is_superuser=True))
    assert APIClient().get(JOBS).data["count"] == 1


def test_admin_suspension_cannot_be_undone_by_the_owner(recruiter_api, published_job, make_user):
    opportunity = Opportunity.objects.get()
    services.admin_suspend(opportunity, make_user(is_staff=True, is_superuser=True), "Offre suspecte")
    assert APIClient().get(JOBS).data["count"] == 0
    refused = recruiter_api.post(f"{JOBS}{published_job['id']}/resume/")
    assert refused.status_code == 403 and refused.data["code"] == "suspended_by_admin"


def test_only_the_owner_manages(recruiter_api, other_recruiter_api, candidate_api, published_job):
    url = f"{JOBS}{published_job['id']}/"
    for outsider in (other_recruiter_api, candidate_api):
        assert outsider.patch(url, {"title": "Piratage de l'offre"}, format="json").status_code == 404
        assert outsider.post(url + "cancel/").status_code == 404
        assert outsider.get(url + "applications/").status_code == 404
        assert outsider.delete(url).status_code == 404
    assert Opportunity.objects.get().title == "Menuisier qualifié pour atelier"


def test_delete_only_unreferenced_drafts(recruiter_api, published_job, job_payload):
    draft = recruiter_api.post(JOBS, job_payload(title="Brouillon à supprimer"), format="json").data
    assert recruiter_api.delete(f"{JOBS}{draft['id']}/").status_code == 204
    assert recruiter_api.delete(f"{JOBS}{published_job['id']}/").status_code == 400


def test_expiry_task(recruiter_api, published_job):
    Opportunity.objects.update(application_deadline=timezone.localdate() - timedelta(days=1))
    assert services.expire_overdue() == 1
    assert Opportunity.objects.get().status == "EXPIRED"
    assert services.expire_overdue() == 0
    assert APIClient().get(JOBS).data["count"] == 0
    # l'offre expirée reste consultable (lien des candidats), mais ne se candidate plus
    detail = APIClient().get(f"{JOBS}{published_job['id']}/")
    assert detail.status_code == 200 and detail.data["apply_blocked_reason"]


# --- Missions ---------------------------------------------------------------
def test_mission_details_and_privacy(api_client, candidate_api, make_candidate, published_mission, apply):
    assert published_mission["kind"] == "MISSION" and published_mission["is_urgent"] is True
    public = api_client.get(f"{MISSIONS}{published_mission['id']}/").data
    assert public["address_details"] == "" and public["start_time"] == "08:00:00"  # adresse privée masquée
    worker = make_candidate()
    assert apply(worker, published_mission["id"], MISSIONS).status_code == 201
    assert worker.get(f"{MISSIONS}{published_mission['id']}/").data["address_details"] == ""
    application_id = candidate_api.get(f"{MISSIONS}{published_mission['id']}/applications/").data[0]["id"]
    assert (
        candidate_api.post(f"/api/v1/mission-applications/{application_id}/accept/", {}, format="json").status_code
        == 200
    )
    assert worker.get(f"{MISSIONS}{published_mission['id']}/").data["address_details"] == "Rue 14, maison bleue"


def test_urgent_offers_are_marked_but_not_boosted(api_client, candidate_api, mission_payload):
    ids = []
    for index, urgent in enumerate((False, True, False)):
        created = candidate_api.post(
            MISSIONS, mission_payload(title=f"Mission numéro {index} de test", is_urgent=urgent), format="json"
        ).data
        candidate_api.post(f"{MISSIONS}{created['id']}/publish/")
        ids.append(created["id"])
    results = api_client.get(MISSIONS).data["results"]
    assert [r["id"] for r in results] == list(reversed(ids))  # ordre chronologique : l'urgence ne change pas le rang
    assert [r["is_urgent"] for r in results] == [False, True, False]
    assert {r["id"] for r in api_client.get(MISSIONS + "?urgent=true").data["results"]} == {ids[1]}


# --- Catalogue et filtres ---------------------------------------------------
def test_catalogs_are_separated_and_public(api_client, published_job, published_mission):
    jobs = api_client.get(JOBS).data
    missions = api_client.get(MISSIONS).data
    assert [j["id"] for j in jobs["results"]] == [published_job["id"]]
    assert [m["id"] for m in missions["results"]] == [published_mission["id"]]
    assert "phone" not in str(jobs) and "phone" not in str(missions)


def test_filters(api_client, recruiter_api, job_payload, professions, skills):
    region = Location.objects.get(code="TG-M")
    other_region = Location.objects.get(code="TG-K")
    today = timezone.localdate()

    def publish(**overrides):
        created = recruiter_api.post(JOBS, job_payload(**overrides), format="json").data
        assert recruiter_api.post(f"{JOBS}{created['id']}/publish/").status_code == 200, created
        return created["id"]

    carpentry = publish(location=region.pk)
    masonry = publish(
        title="Maçon expérimenté en construction",
        category=professions["macon"].category_id,
        profession=professions["macon"].pk,
        skills=[],
        opportunity_type="PERMANENT",
        end_date=None,
        experience="SENIOR",
        compensation_min=200000,
        compensation_max=300000,
        location=other_region.pk,
        work_mode="HYBRID",
    )
    remote = publish(
        title="Rédacteur de contenus à distance",
        category=professions["soudeur"].category_id,
        profession=professions["soudeur"].pk,
        skills=[],
        opportunity_type="PERMANENT",
        end_date=None,
        work_mode="REMOTE",
        locality_details="",
        compensation_min=None,
        compensation_max=None,
        compensation_period="TO_DISCUSS",
        experience="NONE",
    )

    def ids(query=""):
        return {r["id"] for r in api_client.get(f"{JOBS}{query}").data["results"]}

    assert ids() == {carpentry, masonry, remote}
    assert ids("?q=experimente") == {masonry}  # accents ignorés (« expérimenté »)
    assert ids("?q=macon") == {carpentry, masonry}  # métier « Maçon » ou titre
    assert ids("?q=ponçage") == {carpentry}  # compétence recherchée
    assert ids(f"?category={professions['macon'].category_id}") == {carpentry, masonry}
    assert ids(f"?profession={professions['soudeur'].pk}") == {remote}
    assert ids(f"?skill={skills[0].pk}") == {carpentry}
    assert ids("?opportunity_type=PERMANENT") == {masonry, remote}
    assert ids("?opportunity_type=FIXED_TERM") == {carpentry}
    assert ids("?experience=SENIOR") == {masonry}
    assert ids("?remote=true") == {remote}
    assert ids("?work_mode=HYBRID") == {masonry}
    assert ids(f"?region={region.pk}") == {carpentry}
    assert ids("?compensation_min=250000") == {masonry, remote}  # « à discuter » reste affiché
    assert ids("?compensation_max=100000") == {carpentry, remote}
    assert ids(f"?published_after={(today + timedelta(days=1)).isoformat()}") == set()
    assert ids(f"?published_after={today.isoformat()}") == {carpentry, masonry, remote}
    assert ids("?opportunity_type=PERMANENT&experience=SENIOR&q=maçon") == {masonry}  # filtres combinables
    assert api_client.get(f"{JOBS}?compensation_min=abc&experience=NOPE").status_code == 200
    assert api_client.get(f"{JOBS}?page_size=2").data["next"]  # pagination
    assert APIClient().get(MISSIONS).data["count"] == 0


def test_drafts_and_suspended_are_not_public(api_client, recruiter_api, job_payload):
    created = recruiter_api.post(JOBS, job_payload(), format="json").data
    assert api_client.get(f"{JOBS}{created['id']}/").status_code == 404
    recruiter_api.post(f"{JOBS}{created['id']}/publish/")
    assert api_client.get(f"{JOBS}{created['id']}/").status_code == 200
    recruiter_api.post(f"{JOBS}{created['id']}/suspend/")
    assert api_client.get(f"{JOBS}{created['id']}/").status_code == 404
    assert recruiter_api.get(f"{JOBS}{created['id']}/").status_code == 200  # le propriétaire la voit toujours


def test_recruiter_public_page(api_client, recruiter_api, company, job_payload):
    created = recruiter_api.post(JOBS, job_payload(as_organization=True), format="json").data
    recruiter_api.post(f"{JOBS}{created['id']}/publish/")
    page = api_client.get("/api/v1/recruiters/atelier-kara-bois/")
    assert page.status_code == 200 and page.data["recruiter"]["organization_name"] == "Atelier Kara Bois"
    assert [o["id"] for o in page.data["offers"]] == [created["id"]]
    assert "owner" not in str(page.data) and "phone" not in str(page.data)
    assert api_client.get("/api/v1/recruiters/inconnu/").status_code == 404


def test_recruiter_stats(recruiter_api, published_job, make_candidate, apply):
    api = make_candidate()
    application = apply(api, published_job["id"]).data
    stats = recruiter_api.get(JOBS + "mine/stats/").data
    assert stats["published_offers"] == 1 and stats["applications"] == 1 and stats["pending_applications"] == 1
    recruiter_api.post(f"/api/v1/job-applications/{application['id']}/shortlist/", {}, format="json")
    assert recruiter_api.get(JOBS + "mine/stats/").data["shortlisted"] == 1
