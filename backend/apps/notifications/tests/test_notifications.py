import pytest
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from conftest import login

pytestmark = pytest.mark.django_db
URL = "/api/v1/notifications/"


def test_requires_authentication(api_client):
    for path in ("", "unread-count/", "preferences/"):
        assert api_client.get(URL + path).status_code == 401
    assert api_client.post(URL + "read-all/").status_code == 401


def test_events_create_notifications(client_api, make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    Notification.objects.all().delete()
    send_proposal(pro, published_request["id"])
    received = client_api.get(URL).data
    assert received["count"] == 1 and received["results"][0]["type"] == "PROPOSAL_RECEIVED"
    assert received["results"][0]["is_read"] is False
    assert received["results"][0]["target_url"].startswith("/mes-demandes/")


def test_matching_professionals_are_notified_of_new_requests(client_api, make_pro, request_payload):
    matching, other = make_pro("couturier"), make_pro("soudeur")
    created = client_api.post("/api/v1/service-requests/", request_payload(), format="json").data
    client_api.post(f"/api/v1/service-requests/{created['id']}/publish/")
    assert matching.get(URL).data["results"][0]["type"] == "REQUEST_MATCH"
    assert other.get(URL).data["count"] == 0


def test_read_one_and_read_all(client_api, make_pro, published_request, send_proposal):
    for _ in range(2):
        send_proposal(make_pro("couturier"), published_request["id"])
    assert client_api.get(URL + "unread-count/").data["count"] == 2
    first = client_api.get(URL).data["results"][0]
    marked = client_api.post(f"{URL}{first['id']}/read/")
    assert marked.status_code == 200 and marked.data["is_read"] is True
    assert client_api.get(URL + "unread-count/").data["count"] == 1
    assert client_api.get(URL + "?unread=true").data["count"] == 1
    assert client_api.post(URL + "read-all/").data["updated"] == 1
    assert client_api.get(URL + "unread-count/").data["count"] == 0


def test_notifications_are_private(client_api, make_pro, make_user, published_request, send_proposal):
    send_proposal(make_pro("couturier"), published_request["id"])
    notification = Notification.objects.filter(user=client_api.user).first()
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(URL).data["count"] == 0
    assert stranger.post(f"{URL}{notification.pk}/read/").status_code == 404
    assert stranger.post(URL + "read-all/").data["updated"] == 0
    notification.refresh_from_db()
    assert notification.read_at is None


def test_preferences_and_unavailable_channels(client_api, make_pro, published_request, send_proposal):
    current = client_api.get(URL + "preferences/").data
    assert current["channels_available"]["in_app"] is True
    assert current["channels_available"]["email"] is False  # aucun fournisseur d'e-mail configuré

    # Un canal indisponible ne peut pas être activé : on ne prétend pas envoyer.
    email = client_api.put(URL + "preferences/", {"type": "PROPOSAL_RECEIVED", "email": True}, format="json")
    assert email.status_code == 400
    unknown = client_api.put(URL + "preferences/", {"type": "INCONNU", "in_app": True}, format="json")
    assert unknown.status_code == 400

    off = client_api.put(URL + "preferences/", {"type": "PROPOSAL_RECEIVED", "in_app": False}, format="json")
    assert off.status_code == 200
    send_proposal(make_pro("couturier"), published_request["id"])
    assert not Notification.objects.filter(user=client_api.user, type="PROPOSAL_RECEIVED").exists()
