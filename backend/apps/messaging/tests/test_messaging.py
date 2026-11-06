import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from apps.administration.models import AuditLog
from apps.messaging.models import Conversation, Message, UserReport
from apps.notifications.models import Notification
from conftest import login

pytestmark = pytest.mark.django_db
CONVERSATIONS = "/api/v1/conversations/"


def open_conversation(api, request_id, proposal_id=None):
    data = {"request": request_id}
    if proposal_id:
        data["proposal"] = proposal_id
    return api.post(CONVERSATIONS, data, format="json")


def send(api, conversation_id, body="Bonjour"):
    return api.post(f"{CONVERSATIONS}{conversation_id}/messages/", {"body": body}, format="json")


@pytest.fixture
def chat(client_api, published_request, make_pro, send_proposal):
    pro = make_pro("couturier")
    proposal = send_proposal(pro, published_request["id"]).data
    created = open_conversation(client_api, published_request["id"], proposal["id"])
    assert created.status_code == 201, created.content
    return {
        "id": created.data["id"],
        "client": client_api,
        "pro": pro,
        "request_id": published_request["id"],
        "proposal_id": proposal["id"],
    }


def test_client_opens_conversation_from_proposal_and_is_idempotent(chat, client_api):
    again = open_conversation(client_api, chat["request_id"], chat["proposal_id"])
    assert again.status_code == 200 and again.data["id"] == chat["id"]
    assert Conversation.objects.count() == 1


def test_professional_opens_conversation_from_request(client_api, published_request, make_pro):
    pro = make_pro("couturier")
    response = open_conversation(pro, published_request["id"])
    assert response.status_code == 201
    assert client_api.get(CONVERSATIONS).data["count"] == 1


def test_start_conversation_rules(api_client, client_api, published_request, make_pro, make_user):
    assert api_client.post(CONVERSATIONS, {"request": published_request["id"]}, format="json").status_code == 401
    # Le client doit désigner la proposition du professionnel à contacter.
    assert open_conversation(client_api, published_request["id"]).status_code == 400
    # Un utilisateur sans rôle professionnel ne peut pas écrire au client d'une demande.
    other = APIClient()
    login(other, make_user().phone_number)
    assert open_conversation(other, published_request["id"]).status_code in (403, 404)
    assert open_conversation(make_pro("couturier"), "00000000-0000-0000-0000-000000000000").status_code == 404


def test_conversation_is_private(chat, make_user, make_pro):
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    outsider_pro = make_pro("couturier")
    for outsider in (stranger, outsider_pro):
        assert outsider.get(f"{CONVERSATIONS}{chat['id']}/").status_code == 404
        assert outsider.get(f"{CONVERSATIONS}{chat['id']}/messages/").status_code == 404
        assert send(outsider, chat["id"]).status_code == 404
        assert outsider.post(f"{CONVERSATIONS}{chat['id']}/read/").status_code == 404
        assert (
            outsider.post(f"{CONVERSATIONS}{chat['id']}/report/", {"reason": "SPAM"}, format="json").status_code == 404
        )
        assert outsider.get(CONVERSATIONS).data["count"] == 0
    assert APIClient().get(f"{CONVERSATIONS}{chat['id']}/").status_code == 401


def test_send_receive_and_read_receipts(chat):
    assert send(chat["client"], chat["id"], "  Bonjour, quand êtes-vous disponible ?  ").status_code == 201
    assert send(chat["client"], chat["id"], "Merci").status_code == 201

    assert chat["pro"].get(CONVERSATIONS).data["results"][0]["unread_count"] == 2
    assert chat["pro"].get("/api/v1/messages/unread-count/").data["count"] == 2
    assert chat["client"].get("/api/v1/messages/unread-count/").data["count"] == 0

    history = chat["pro"].get(f"{CONVERSATIONS}{chat['id']}/messages/").data
    assert [m["body"] for m in history["results"]] == ["Bonjour, quand êtes-vous disponible ?", "Merci"]
    assert all(not m["is_mine"] for m in history["results"])
    mine = chat["client"].get(f"{CONVERSATIONS}{chat['id']}/messages/").data["results"]
    assert all(m["is_mine"] and not m["is_read"] for m in mine)

    assert chat["pro"].post(f"{CONVERSATIONS}{chat['id']}/read/").status_code == 204
    assert chat["pro"].get("/api/v1/messages/unread-count/").data["count"] == 0
    mine = chat["client"].get(f"{CONVERSATIONS}{chat['id']}/messages/").data["results"]
    assert all(m["is_read"] for m in mine)


def test_polling_after_and_before(chat):
    for index in range(3):
        send(chat["client"], chat["id"], f"m{index}")
    url = f"{CONVERSATIONS}{chat['id']}/messages/"
    page = chat["pro"].get(url, {"limit": 2}).data
    assert [m["body"] for m in page["results"]] == ["m1", "m2"] and page["has_more"] is True
    older = chat["pro"].get(url, {"before": page["results"][0]["created_at"]}).data
    assert [m["body"] for m in older["results"]] == ["m0"]
    newer = chat["pro"].get(url, {"after": page["results"][0]["created_at"]}).data
    assert [m["body"] for m in newer["results"]] == ["m2"]
    assert chat["pro"].get(url, {"after": "hier"}).status_code == 400


def test_message_validation(chat):
    assert send(chat["client"], chat["id"], "   ").status_code == 400
    assert send(chat["client"], chat["id"], "x" * 5000).status_code == 400
    assert Message.objects.count() == 0


def test_new_message_notification_is_collapsed(chat):
    for _ in range(3):
        send(chat["client"], chat["id"], "Ping")
    notifications = Notification.objects.filter(user=chat["pro"].user, type="MESSAGE_RECEIVED")
    assert notifications.count() == 1
    assert chat["id"] in notifications.get().target_url
    assert not Notification.objects.filter(user=chat["client"].user, type="MESSAGE_RECEIVED").exists()


PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_attachments_are_validated_and_private(chat, make_user):
    url = f"{CONVERSATIONS}{chat['id']}/messages/"
    good = SimpleUploadedFile("photo.png", PNG, "image/png")
    response = chat["client"].post(url, {"body": "Voici", "files": [good]}, format="multipart")
    assert response.status_code == 201, response.content
    attachment = response.data["attachments"][0]

    download = f"/api/v1/messages/attachments/{attachment['id']}/"
    ok = chat["pro"].get(download)
    assert ok.status_code == 200
    assert ok["Cache-Control"] == "private, no-store" and ok["X-Content-Type-Options"] == "nosniff"
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(download).status_code == 404
    assert APIClient().get(download).status_code == 401

    fake = SimpleUploadedFile("virus.png", b"MZ-not-an-image", "image/png")
    assert chat["client"].post(url, {"files": [fake]}, format="multipart").status_code == 400
    exe = SimpleUploadedFile("run.exe", b"MZ\x90\x00", "application/octet-stream")
    assert chat["client"].post(url, {"files": [exe]}, format="multipart").status_code == 400
    too_big = SimpleUploadedFile("big.pdf", b"%PDF-1.4\n" + b"0" * (6 * 1024 * 1024), "application/pdf")
    assert chat["client"].post(url, {"files": [too_big]}, format="multipart").status_code == 400
    assert Message.objects.count() == 1


def test_block_prevents_messages_both_ways(chat):
    blocked = chat["pro"].user
    assert chat["client"].post("/api/v1/blocks/", {"user": str(blocked.pk)}, format="json").status_code == 201
    assert send(chat["client"], chat["id"]).status_code == 403
    refused = send(chat["pro"], chat["id"])
    assert refused.status_code == 403 and refused.data["code"] == "user_blocked"
    assert chat["client"].get(CONVERSATIONS).data["results"][0]["blocked_by_me"] is True

    assert chat["client"].delete(f"/api/v1/blocks/{blocked.pk}/").status_code == 204
    assert send(chat["pro"], chat["id"]).status_code == 201
    assert chat["client"].delete(f"/api/v1/blocks/{blocked.pk}/").status_code == 404
    own = {"user": str(chat["client"].user.pk)}
    assert chat["client"].post("/api/v1/blocks/", own, format="json").status_code == 400


def test_report_user_once(chat):
    url = f"{CONVERSATIONS}{chat['id']}/report/"
    first = chat["client"].post(url, {"reason": "FRAUD", "details": "Paiement hors plateforme"}, format="json")
    assert first.status_code == 201
    assert chat["client"].post(url, {"reason": "FRAUD"}, format="json").status_code == 409
    assert chat["client"].post(url, {"reason": "INCONNU"}, format="json").status_code == 400
    report = UserReport.objects.get()
    assert report.reporter == chat["client"].user and report.reported == chat["pro"].user and report.status == "OPEN"


def test_admin_reads_messages_only_with_open_report(chat, make_user, client):
    send(chat["client"], chat["id"], "Contenu confidentiel")
    admin = make_user(is_staff=True, is_superuser=True)
    client.force_login(admin)
    url = reverse("admin:messaging_conversation_messages", args=[chat["id"]])

    assert client.get(url).status_code == 404  # aucun signalement ouvert : contenu privé
    assert not AuditLog.objects.filter(action="conversation.messages_viewed").exists()

    chat["pro"].post(f"{CONVERSATIONS}{chat['id']}/report/", {"reason": "SPAM"}, format="json")
    page = client.get(url)
    assert page.status_code == 200 and "Contenu confidentiel" in page.content.decode()
    assert AuditLog.objects.filter(action="conversation.messages_viewed", actor=admin).count() == 1

    staff = make_user(is_staff=True)
    client.force_login(staff)
    assert client.get(url).status_code in (302, 403, 404)
