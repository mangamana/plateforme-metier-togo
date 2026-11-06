from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.reviews.models import Review, ReviewReport
from apps.reviews.services import set_visibility
from apps.services.models import ServiceRequest
from conftest import login

pytestmark = pytest.mark.django_db
URL = "/api/v1/reviews/"

RATINGS = {
    "rating_overall": 5,
    "rating_quality": 5,
    "rating_timeliness": 4,
    "rating_communication": 5,
    "rating_professionalism": 4,
    "comment": "Très belle robe, livrée dans les temps.",
}


def review(api, request_id, **overrides):
    return api.post(URL, {"request": request_id, **RATINGS, **overrides}, format="json")


def profile_reviews(api, slug, **params):
    return api.get(f"/api/v1/profiles/{slug}/reviews/", params)


def test_client_reviews_completed_service(client_api, completed_job):
    response = review(client_api, completed_job["request_id"])
    assert response.status_code == 201, response.content
    assert response.data["rating_overall"] == 5 and response.data["is_mine"] is True
    assert response.data["author_name"] == "Kofi A."  # le nom de famille n'est pas exposé en entier
    assert response.data["professional_slug"] == completed_job["pro"].profile.slug
    assert Notification.objects.filter(user=completed_job["pro"].user, type="REVIEW_RECEIVED").count() == 1


def test_cannot_review_uncompleted_service(client_api, selected_job, published_request):
    for request_id in (selected_job["request_id"],):  # prestataire choisi mais prestation non terminée
        refused = review(client_api, request_id)
        assert refused.status_code == 400 and refused.data["code"] == "invalid_transition"
    assert not Review.objects.exists()


def test_cannot_review_open_or_cancelled_request(client_api, published_request):
    assert review(client_api, published_request["id"]).status_code in (400, 404)
    client_api.post(f"/api/v1/service-requests/{published_request['id']}/cancel/")
    assert review(client_api, published_request["id"]).status_code in (400, 404)
    assert not Review.objects.exists()


def test_one_review_per_service(client_api, completed_job):
    assert review(client_api, completed_job["request_id"]).status_code == 201
    duplicate = review(client_api, completed_job["request_id"], rating_overall=1)
    assert duplicate.status_code == 409 and duplicate.data["code"] == "already_reviewed"
    assert Review.objects.count() == 1


def test_only_the_client_of_the_service_can_review(api_client, completed_job, make_user):
    assert review(api_client, completed_job["request_id"]).status_code == 401
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert review(stranger, completed_job["request_id"]).status_code in (403, 404)
    # Le professionnel ne peut pas s'évaluer lui-même.
    assert review(completed_job["pro"], completed_job["request_id"]).status_code in (403, 404)
    assert not Review.objects.exists()


def test_own_activity_cannot_be_reviewed(make_pro, request_payload, send_proposal):
    """Un utilisateur client ET professionnel ne peut pas évaluer sa propre activité."""
    pro = make_pro("couturier")
    created = pro.post("/api/v1/service-requests/", request_payload(), format="json").data
    ServiceRequest.objects.filter(pk=created["id"]).update(
        status="COMPLETED", provider=pro.profile, completed_at=timezone.now()
    )
    refused = review(pro, created["id"])
    assert refused.status_code == 403 and refused.data["code"] == "own_activity"


def test_review_window_expires(client_api, completed_job, settings):
    old = timezone.now() - timedelta(days=settings.REVIEW_WINDOW_DAYS + 1)
    ServiceRequest.objects.filter(pk=completed_job["request_id"]).update(completed_at=old)
    refused = review(client_api, completed_job["request_id"])
    assert refused.status_code == 400 and not Review.objects.exists()


@pytest.mark.parametrize(
    "override",
    [
        {"rating_overall": 0},
        {"rating_quality": 6},
        {"rating_timeliness": None},
        {"rating_overall": "bon"},
        {"comment": "x" * 3000},
    ],
)
def test_review_validation(client_api, completed_job, override):
    assert review(client_api, completed_job["request_id"], **override).status_code == 400
    assert not Review.objects.exists()


def test_comment_is_optional(client_api, completed_job):
    assert review(client_api, completed_job["request_id"], comment="").status_code == 201


def test_public_profile_shows_average_and_sorting(client_api, make_pro, request_payload, send_proposal, api_client):
    pro = make_pro("couturier")
    slug = pro.profile.slug
    for overall in (5, 3):
        created = client_api.post("/api/v1/service-requests/", request_payload(), format="json").data
        client_api.post(f"/api/v1/service-requests/{created['id']}/publish/")
        proposal = send_proposal(pro, created["id"]).data
        client_api.post(f"/api/v1/proposals/{proposal['id']}/accept/")
        client_api.post(f"/api/v1/service-requests/{created['id']}/complete/")
        assert review(client_api, created["id"], rating_overall=overall).status_code == 201

    page = profile_reviews(api_client, slug).data  # lisible sans connexion
    assert page["count"] == 2
    assert page["summary"]["count"] == 2 and page["summary"]["average"] == 4.0
    assert page["summary"]["completed_jobs"] == 2
    best = profile_reviews(api_client, slug, ordering="best").data["results"]
    assert [r["rating_overall"] for r in best] == [5, 3]
    worst = profile_reviews(api_client, slug, ordering="worst").data["results"]
    assert [r["rating_overall"] for r in worst] == [3, 5]
    assert profile_reviews(api_client, "inconnu").status_code == 404
    public = api_client.get(f"/api/v1/profiles/{slug}/").data
    assert public["reputation"]["average"] == 4.0 and public["reputation"]["count"] == 2


def test_hidden_review_is_excluded_from_average(client_api, completed_job, make_user, api_client):
    review(client_api, completed_job["request_id"])
    slug = completed_job["pro"].profile.slug
    admin = make_user(is_staff=True, is_superuser=True)
    set_visibility(Review.objects.get(), admin, hidden=True, reason="Propos injurieux")

    page = profile_reviews(api_client, slug).data
    assert page["count"] == 0 and page["summary"]["count"] == 0 and page["summary"]["average"] is None
    # L'auteur voit toujours son propre avis et son statut.
    mine = client_api.get(URL + "?scope=given").data["results"]
    assert mine[0]["status"] == "HIDDEN"

    set_visibility(Review.objects.get(), admin, hidden=False)
    assert profile_reviews(api_client, slug).data["summary"]["count"] == 1


def test_professional_lists_received_reviews_and_replies_once(client_api, completed_job):
    pro = completed_job["pro"]
    created = review(client_api, completed_job["request_id"]).data
    received = pro.get(URL + "?scope=received").data
    assert received["count"] == 1 and received["results"][0]["id"] == created["id"]
    assert client_api.get(URL + "?scope=received").data["count"] == 0

    reply_url = f"{URL}{created['id']}/reply/"
    assert client_api.post(reply_url, {"reply": "Merci"}, format="json").status_code == 404
    assert pro.post(reply_url, {"reply": ""}, format="json").status_code == 400
    ok = pro.post(reply_url, {"reply": "Merci pour votre confiance !"}, format="json")
    assert ok.status_code == 200 and ok.data["reply"] == "Merci pour votre confiance !"
    assert pro.post(reply_url, {"reply": "Encore"}, format="json").status_code == 409


def test_report_review(client_api, completed_job, make_user):
    created = review(client_api, completed_job["request_id"]).data
    url = f"{URL}{created['id']}/report/"
    pro = completed_job["pro"]
    assert (
        pro.post(url, {"reason": "FALSE", "details": "Je ne connais pas ce client"}, format="json").status_code == 201
    )
    assert pro.post(url, {"reason": "FALSE"}, format="json").status_code == 409
    assert pro.post(url, {"reason": "INCONNU"}, format="json").status_code == 400
    assert client_api.post(url, {"reason": "OTHER"}, format="json").status_code == 403  # pas son propre avis
    assert APIClient().post(url, {"reason": "OTHER"}, format="json").status_code == 401
    assert ReviewReport.objects.count() == 1 and ReviewReport.objects.get().status == "OPEN"
