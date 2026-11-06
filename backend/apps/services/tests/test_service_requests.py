from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role
from apps.accounts.services.roles import revoke_role
from apps.administration.models import AuditLog
from apps.locations.models import Location
from apps.notifications.models import Notification
from apps.services.models import ServiceRequest
from conftest import login

pytestmark = pytest.mark.django_db
URL = "/api/v1/service-requests/"


def detail(request_id):
    return f"{URL}{request_id}/"


# 1. Création d'une demande par un client
def test_client_creates_draft_request(client_api, request_payload):
    response = client_api.post(URL, request_payload(), format="json")
    assert response.status_code == 201, response.content
    assert response.data["status"] == "DRAFT"
    assert response.data["category"]["name"] == "Artisanat et textile"
    assert response.data["allowed_actions"] == ["edit", "publish", "cancel", "delete"]
    assert ServiceRequest.objects.get().client == client_api.user
    assert [e["event"] for e in client_api.get(detail(response.data["id"]) + "events/").data] == ["CREATED"]


# 2. Impossibilité pour un visiteur de publier une demande
def test_visitor_cannot_create_request(api_client, request_payload):
    assert api_client.post(URL, request_payload(), format="json").status_code == 401
    assert api_client.get(URL).status_code == 401
    assert not ServiceRequest.objects.exists()


def test_user_without_client_role_is_refused(client_api, request_payload):
    revoke_role(client_api.user, Role.objects.get(code="CLIENT"))
    assert client_api.post(URL, request_payload(), format="json").status_code == 403


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"title": "abc"}, "title"),
        ({"description": "court"}, "description"),
        ({"budget_min": 90000, "budget_max": 1000}, "budget_max"),
        ({"desired_date": "2020-01-01"}, "desired_date"),
        ({"urgency": "IMMEDIATE"}, "urgency"),
    ],
)
def test_request_validation(client_api, request_payload, override, field):
    response = client_api.post(URL, request_payload(**override), format="json")
    assert response.status_code == 400
    assert field in response.data["fields"]


def test_profession_must_belong_to_category(client_api, request_payload, professions):
    response = client_api.post(URL, request_payload(profession=professions["macon"].pk), format="json")
    assert response.status_code == 400 and "profession" in response.data["fields"]
    other_specialty = professions["macon"].specialties.first().pk
    response = client_api.post(URL, request_payload(specialty=other_specialty), format="json")
    assert response.status_code == 400 and "specialty" in response.data["fields"]


# Publication
def test_publish_sets_dates_and_requires_verified_phone(make_user, request_payload):
    api = APIClient()
    user = make_user(phone_verified=False)
    login(api, user.phone_number)
    created = api.post(URL, request_payload(), format="json").data
    refused = api.post(detail(created["id"]) + "publish/")
    assert refused.status_code == 403 and refused.data["code"] == "phone_not_verified"

    user.phone_verified = True
    user.save()
    published = api.post(detail(created["id"]) + "publish/")
    assert published.status_code == 200 and published.data["status"] == "PUBLISHED"
    assert published.data["expires_at"] and published.data["published_at"]
    assert api.post(detail(created["id"]) + "publish/").status_code == 400  # déjà publiée


def test_publication_notifies_only_matching_professionals(client_api, make_pro, request_payload):
    seamstress = make_pro("couturier")
    mason = make_pro("macon")
    draft = client_api.post(URL, request_payload(), format="json").data
    client_api.post(detail(draft["id"]) + "publish/")

    notified = Notification.objects.filter(type="REQUEST_MATCH")
    assert list(notified.values_list("user", flat=True)) == [seamstress.user.pk]
    assert notified.get().target_url == f"/demandes/{draft['id']}"
    assert not Notification.objects.filter(user=mason.user).exists()
    assert not Notification.objects.filter(user=client_api.user).exists()


# Consultation par le client
def test_client_sees_only_own_requests(client_api, make_user, request_payload):
    mine = client_api.post(URL, request_payload(), format="json").data
    other = APIClient()
    login(other, make_user().phone_number)
    other.post(URL, request_payload(title="Demande d'un autre client"), format="json")

    listing = client_api.get(URL).data
    assert listing["count"] == 1 and listing["results"][0]["id"] == mine["id"]
    assert client_api.get(URL + "?status=PUBLISHED").data["count"] == 0
    other_id = ServiceRequest.objects.get(title="Demande d'un autre client").pk
    assert client_api.get(detail(other_id)).status_code == 404  # brouillon d'autrui : introuvable
    assert client_api.patch(detail(other_id), {"title": "Piraté !"}, format="json").status_code == 404


def test_edit_rules_by_status(client_api, request_payload, published_request):
    request_id = published_request["id"]
    response = client_api.patch(detail(request_id), {"budget_max": 80000}, format="json")
    assert response.status_code == 200 and response.data["budget_max"] == 80000
    assert [e["event"] for e in client_api.get(detail(request_id) + "events/").data][-1] == "UPDATED"

    client_api.post(detail(request_id) + "cancel/")
    refused = client_api.patch(detail(request_id), {"title": "Nouveau titre"}, format="json")
    assert refused.status_code == 400 and refused.data["code"] == "invalid_transition"


def test_only_drafts_can_be_deleted(client_api, request_payload, published_request):
    draft = client_api.post(URL, request_payload(), format="json").data
    assert client_api.delete(detail(draft["id"])).status_code == 204
    assert client_api.delete(detail(published_request["id"])).status_code == 400
    assert ServiceRequest.objects.count() == 1


def test_cancel_requires_reason_after_selection(client_api, selected_job):
    response = client_api.post(detail(selected_job["request_id"]) + "cancel/", {}, format="json")
    assert response.status_code == 400 and "reason" in response.data["fields"]
    response = client_api.post(
        detail(selected_job["request_id"]) + "cancel/", {"reason": "Projet reporté"}, format="json"
    )
    assert response.status_code == 200 and response.data["status"] == "CANCELLED"
    # Le prestataire retenu est prévenu.
    assert Notification.objects.filter(user=selected_job["pro"].user, title="Demande annulée").exists()


# 3. Consultation des demandes par un professionnel
def test_professional_browses_available_requests(client_api, make_pro, request_payload, published_request):
    client_api.post(URL, request_payload(title="Brouillon invisible"), format="json")
    pro = make_pro("couturier")
    listing = pro.get(URL + "available/")
    assert listing.status_code == 200 and listing.data["count"] == 1
    item = listing.data["results"][0]
    assert item["id"] == published_request["id"] and item["client_name"] == "Kofi A."
    assert item["allowed_actions"] == ["send_proposal"]


def test_available_requests_are_not_exposed_to_visitors_or_clients_only(api_client, client_api, published_request):
    assert api_client.get(URL + "available/").status_code == 401
    assert client_api.get(URL + "available/").status_code == 403


def test_available_requests_exclude_own_requests(make_pro, request_payload):
    pro = make_pro("couturier")
    pro.post(URL, request_payload(), format="json")  # un professionnel est aussi client
    created = ServiceRequest.objects.get()
    pro.post(detail(created.pk) + "publish/")
    assert pro.get(URL + "available/").data["count"] == 0


def test_available_request_filters(client_api, make_pro, request_payload, professions):
    region = Location.objects.get(code="TG-M")
    other_region = Location.objects.get(code="TG-K")

    def publish(**overrides):
        created = client_api.post(URL, request_payload(**overrides), format="json").data
        client_api.post(detail(created["id"]) + "publish/")
        return created["id"]

    sewing = publish(urgency="URGENT", location=region.pk, budget_min=10000, budget_max=30000)
    masonry = publish(
        title="Construction d'un mur de clôture",
        category=professions["macon"].category_id,
        profession=professions["macon"].pk,
        location=other_region.pk,
        budget_min=200000,
        budget_max=400000,
    )
    anything = publish(title="Besoin de couture sans budget", budget_min=None, budget_max=None)
    pro = make_pro("couturier")

    def ids(query=""):
        return {r["id"] for r in pro.get(f"{URL}available/{query}").data["results"]}

    assert ids() == {sewing, masonry, anything}
    assert ids(f"?category={professions['macon'].category_id}") == {masonry}
    assert ids(f"?profession={professions['macon'].pk}") == {masonry}
    assert ids(f"?region={region.pk}") == {sewing}
    assert ids("?urgency=URGENT") == {sewing}
    assert ids("?q=mur+de+cloture") == {masonry}  # accents ignorés
    assert ids("?budget_max=50000") == {sewing, anything}  # budget non précisé : conservé
    assert ids("?budget_min=300000") == {masonry, anything}
    assert ids("?matching=true") == {sewing, anything}  # métier de couturier uniquement
    assert next(iter(pro.get(f"{URL}available/?ordering=urgency").data["results"]))["id"] == sewing
    assert pro.get(f"{URL}available/?region=abc").status_code == 200  # paramètre invalide ignoré


# Confidentialité des informations du client
def test_client_private_data_never_exposed_to_professionals(client_api, make_pro, request_payload):
    created = client_api.post(URL, request_payload(address_details="Maison bleue près du marché"), format="json").data
    client_api.post(detail(created["id"]) + "publish/")
    pro = make_pro("couturier")
    body = pro.get(detail(created["id"])).content.decode()
    for secret in (client_api.user.phone_number, "Maison bleue", "Adjovi", "client_id"):
        assert secret not in body, secret
    assert pro.get(detail(created["id"])).data["address_details"] == ""
    assert "Maison bleue" in str(client_api.get(detail(created["id"])).data)


def test_selected_provider_sees_address_but_others_lose_access(client_api, make_pro, request_payload, send_proposal):
    created = client_api.post(URL, request_payload(address_details="Maison bleue près du marché"), format="json").data
    client_api.post(detail(created["id"]) + "publish/")
    chosen, rival, stranger = make_pro("couturier"), make_pro("couturier"), make_pro("couturier")
    proposal = send_proposal(chosen, created["id"]).data
    send_proposal(rival, created["id"])
    client_api.post(f"/api/v1/proposals/{proposal['id']}/accept/")

    assert chosen.get(detail(created["id"])).data["address_details"] == "Maison bleue près du marché"
    assert rival.get(detail(created["id"])).data["address_details"] == ""  # a répondu mais n'est pas retenu
    assert stranger.get(detail(created["id"])).status_code == 404  # demande plus publiée, aucune réponse


# Cycle de vie : démarrer et terminer
def test_start_and_complete_flow(client_api, selected_job):
    request_id, pro = selected_job["request_id"], selected_job["pro"]
    assert client_api.post(detail(request_id) + "start/").status_code == 403  # le client ne démarre pas

    started = pro.post(detail(request_id) + "start/")
    assert started.status_code == 200 and started.data["status"] == "IN_PROGRESS"
    assert pro.post(detail(request_id) + "start/").status_code == 400
    assert Notification.objects.filter(user=client_api.user, title="Prestation démarrée").exists()

    assert pro.post(detail(request_id) + "complete/").status_code == 403  # seul le client termine
    done = client_api.post(detail(request_id) + "complete/")
    assert done.status_code == 200 and done.data["status"] == "COMPLETED"
    assert done.data["can_review"] is True and done.data["allowed_actions"] == []
    events = [e["event"] for e in client_api.get(detail(request_id) + "events/").data]
    assert events == ["CREATED", "PUBLISHED", "PROVIDER_SELECTED", "STARTED", "COMPLETED"]
    assert pro.get(detail(request_id) + "events/").status_code == 200


def test_cannot_complete_before_selection(client_api, published_request):
    response = client_api.post(detail(published_request["id"]) + "complete/")
    assert response.status_code == 400 and response.data["code"] == "invalid_transition"


# Pièces jointes
def test_attachments_upload_download_and_rules(client_api, make_pro, make_user, request_payload, image_upload):
    created = client_api.post(URL, request_payload(), format="json").data
    base = detail(created["id"]) + "attachments/"
    upload = client_api.post(base, {"file": image_upload("plan.jpg", with_gps=True)}, format="multipart")
    assert upload.status_code == 201, upload.content
    attachment = upload.data
    assert attachment["kind"] == "image" and attachment["content_type"] == "image/webp"

    pdf = SimpleUploadedFile("devis.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\n%%EOF", "application/pdf")
    assert client_api.post(base, {"file": pdf}, format="multipart").data["kind"] == "document"
    bad = SimpleUploadedFile("virus.exe", b"MZ\x90\x00", "application/octet-stream")
    assert client_api.post(base, {"file": bad}, format="multipart").status_code == 400
    fake = SimpleUploadedFile("photo.jpg", b"<?php echo 1; ?>", "image/jpeg")
    assert client_api.post(base, {"file": fake}, format="multipart").status_code == 400

    client_api.post(detail(created["id"]) + "publish/")
    path = f"/api/v1/service-requests/{created['id']}/attachments/{attachment['id']}/download/"
    owner_download = client_api.get(path)
    assert owner_download.status_code == 200 and owner_download["Cache-Control"] == "private, no-store"
    assert make_pro("couturier").get(path).status_code == 200  # un professionnel voit les pièces d'une demande publiée
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(path).status_code == 404
    assert APIClient().get(path).status_code == 401
    assert stranger.delete(base + f"{attachment['id']}/").status_code == 404


def test_attachment_limit(client_api, request_payload, image_upload, settings):
    settings.REQUEST_MAX_ATTACHMENTS = 2
    created = client_api.post(URL, request_payload(), format="json").data
    base = detail(created["id"]) + "attachments/"
    for _ in range(2):
        assert client_api.post(base, {"file": image_upload()}, format="multipart").status_code == 201
    assert client_api.post(base, {"file": image_upload()}, format="multipart").status_code == 400


# Tâches planifiées
def test_scheduled_task_expires_requests_and_sends_reminders_once(
    client_api, make_pro, published_request, send_proposal
):
    pro = make_pro("couturier")
    send_proposal(pro, published_request["id"])
    request = ServiceRequest.objects.get()

    ServiceRequest.objects.filter(pk=request.pk).update(expires_at=timezone.now() + timedelta(days=2))
    call_command("run_scheduled_tasks")
    call_command("run_scheduled_tasks")  # idempotent
    assert Notification.objects.filter(user=client_api.user, type="REMINDER").count() == 1

    ServiceRequest.objects.filter(pk=request.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    call_command("run_scheduled_tasks")
    request.refresh_from_db()
    assert request.status == "EXPIRED"
    assert request.proposals.get().status == "EXPIRED"
    assert Notification.objects.filter(user=client_api.user, title="Demande expirée").exists()
    assert Notification.objects.filter(user=pro.user, title="Demande expirée").exists()
    assert pro.get(URL + "available/").data["count"] == 0


def test_moderation_removes_abusive_request(client_api, make_user, published_request):
    from apps.services import services

    admin = make_user(is_superuser=True, is_staff=True)
    request = ServiceRequest.objects.get()
    services.moderate_remove(request, admin, "Contenu injurieux")
    request.refresh_from_db()
    assert request.status == "CANCELLED" and request.moderation_note == "Contenu injurieux"
    assert AuditLog.objects.filter(action="service_request.moderated", actor=admin).exists()
    assert Notification.objects.filter(user=client_api.user, title="Demande retirée").exists()
