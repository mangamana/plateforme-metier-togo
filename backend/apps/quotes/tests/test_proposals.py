import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.quotes.models import Proposal
from apps.services.models import ServiceRequest
from conftest import PROPOSAL, login

pytestmark = pytest.mark.django_db
URL = "/api/v1/proposals/"


def decide(api, proposal_id, action, **data):
    return api.post(f"{URL}{proposal_id}/{action}/", data, format="json")


# 4. Envoi d'une proposition
def test_professional_sends_proposal(client_api, make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    response = send_proposal(pro, published_request["id"], conditions="Acompte de 50 %.", valid_until="2999-01-01")
    assert response.status_code == 201, response.content
    assert response.data["status"] == "PENDING" and response.data["amount"] == 35000
    assert response.data["allowed_actions"] == ["edit", "withdraw"]
    assert response.data["professional"]["slug"] == pro.profile.slug
    assert response.data["professional"]["reputation"] == {
        "average": None,
        "count": 0,
        "completed_jobs": 0,
        "criteria": {"quality": None, "timeliness": None, "communication": None, "professionalism": None},
    }
    notification = Notification.objects.get(user=client_api.user, type="PROPOSAL_RECEIVED")
    assert "35 000 FCFA" in notification.body and notification.target_url == f"/mes-demandes/{published_request['id']}"
    assert client_api.get(f"/api/v1/service-requests/{published_request['id']}/").data["proposals_count"] == 1


def test_who_can_send_proposals(api_client, client_api, make_pro, published_request, send_proposal):
    request_id = published_request["id"]
    assert api_client.post(URL, {"request": request_id, **PROPOSAL}, format="json").status_code == 401
    assert send_proposal(client_api, request_id).status_code == 403  # rôle PROFESSIONAL requis

    unpublished = make_pro("couturier", publish=False)
    refused = send_proposal(unpublished, request_id)
    assert refused.status_code == 403 and refused.data["code"] == "profile_not_published"

    unverified = make_pro("couturier", phone_verified=False, publish=False)
    assert send_proposal(unverified, request_id).status_code == 403


def test_cannot_answer_own_request(make_pro, request_payload, send_proposal):
    pro = make_pro("couturier")
    created = pro.post("/api/v1/service-requests/", request_payload(), format="json").data
    pro.post(f"/api/v1/service-requests/{created['id']}/publish/")
    response = send_proposal(pro, created["id"])
    assert response.status_code == 403 and response.data["code"] == "own_request"


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"amount": 0}, "amount"),
        ({"delay_days": 0}, "delay_days"),
        ({"description": "court"}, "description"),
        ({"available_from": "2020-01-01"}, "available_from"),
        ({"valid_until": "2020-01-01"}, "valid_until"),
    ],
)
def test_proposal_validation(make_pro, published_request, send_proposal, override, field):
    response = send_proposal(make_pro("couturier"), published_request["id"], **override)
    assert response.status_code == 400 and field in response.data["fields"]


def test_request_must_be_open(client_api, make_pro, published_request, send_proposal):
    client_api.post(f"/api/v1/service-requests/{published_request['id']}/cancel/")
    response = send_proposal(make_pro("couturier"), published_request["id"])
    assert response.status_code in (400, 404)
    assert not Proposal.objects.exists()


# Règle : une seule proposition active par professionnel et par demande
def test_single_active_proposal_per_professional(make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    first = send_proposal(pro, published_request["id"])
    duplicate = send_proposal(pro, published_request["id"], amount=1000)
    assert duplicate.status_code == 409 and duplicate.data["code"] == "proposal_exists"
    assert Proposal.objects.count() == 1

    assert decide(pro, first.data["id"], "withdraw").data["status"] == "WITHDRAWN"
    assert send_proposal(pro, published_request["id"]).status_code == 201  # nouvelle proposition après retrait


def test_database_enforces_active_proposal_and_single_acceptance(make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    send_proposal(pro, published_request["id"])
    existing = Proposal.objects.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        Proposal.objects.create(
            request=existing.request, professional=existing.professional, amount=1, delay_days=1, description="doublon"
        )
    other = make_pro("couturier")
    existing.status = "ACCEPTED"
    existing.save()
    with pytest.raises(IntegrityError), transaction.atomic():
        Proposal.objects.create(
            request=existing.request,
            professional=other.profile,
            amount=1,
            delay_days=1,
            description="deuxième acceptée",
            status="ACCEPTED",
        )


def test_rejected_professional_cannot_resubmit(client_api, make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    proposal = send_proposal(pro, published_request["id"]).data
    assert decide(client_api, proposal["id"], "reject", note="Trop cher").status_code == 200
    again = send_proposal(pro, published_request["id"])
    assert again.status_code == 409 and again.data["code"] == "proposal_rejected"


# Consultation et comparaison
def test_visibility_of_proposals(client_api, make_pro, make_user, published_request, send_proposal):
    first, second = make_pro("couturier"), make_pro("couturier")
    one = send_proposal(first, published_request["id"], amount=30000).data
    send_proposal(second, published_request["id"], amount=45000)

    received = client_api.get(f"{URL}?scope=received&request={published_request['id']}")
    assert received.data["count"] == 2
    assert {p["amount"] for p in received.data["results"]} == {30000, 45000}
    assert first.get(f"{URL}?scope=sent").data["count"] == 1
    assert client_api.get(f"{URL}{one['id']}/").status_code == 200
    assert first.get(f"{URL}{one['id']}/").status_code == 200
    assert second.get(f"{URL}{one['id']}/").status_code == 404  # un concurrent ne voit pas la proposition d'un autre

    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(f"{URL}{one['id']}/").status_code == 404
    assert stranger.get(URL + "?scope=received").data["count"] == 0
    assert client_api.get(f"{URL}?request=pas-un-uuid").data["count"] == 0


def test_professional_edits_pending_proposal_only(client_api, make_pro, published_request, send_proposal):
    pro = make_pro("couturier")
    proposal = send_proposal(pro, published_request["id"]).data
    edited = pro.patch(f"{URL}{proposal['id']}/", {"amount": 32000}, format="json")
    assert edited.status_code == 200 and edited.data["amount"] == 32000
    assert client_api.patch(f"{URL}{proposal['id']}/", {"amount": 1}, format="json").status_code == 403
    decide(client_api, proposal["id"], "accept")
    assert pro.patch(f"{URL}{proposal['id']}/", {"amount": 1}, format="json").status_code == 400


# 5. Acceptation d'une proposition
def test_accept_proposal_closes_the_others(client_api, make_pro, published_request, send_proposal):
    request_id = published_request["id"]
    winner, loser_one, loser_two = make_pro("couturier"), make_pro("couturier"), make_pro("couturier")
    chosen = send_proposal(winner, request_id, amount=40000).data
    other_one = send_proposal(loser_one, request_id).data
    other_two = send_proposal(loser_two, request_id).data
    Notification.objects.all().delete()

    response = decide(client_api, chosen["id"], "accept")
    assert response.status_code == 200 and response.data["status"] == "ACCEPTED"
    assert response.data["allowed_actions"] == []

    request = ServiceRequest.objects.get()
    assert (
        request.status == "PROVIDER_SELECTED" and request.provider == winner.profile and request.agreed_amount == 40000
    )
    statuses = {str(pk): st for pk, st in Proposal.objects.values_list("pk", "status")}
    assert statuses[other_one["id"]] == statuses[other_two["id"]] == "REJECTED"
    assert Proposal.objects.filter(status="ACCEPTED").count() == 1
    assert "autre proposition" in Proposal.objects.get(pk=other_one["id"]).decision_note

    # Le client et les professionnels concernés sont notifiés.
    assert Notification.objects.filter(user=winner.user, type="PROPOSAL_ACCEPTED").count() == 1
    assert Notification.objects.filter(user=loser_one.user, type="PROPOSAL_REJECTED").count() == 1
    assert Notification.objects.filter(user=loser_two.user, type="PROPOSAL_REJECTED").count() == 1
    detail = client_api.get(f"/api/v1/service-requests/{request_id}/").data
    assert detail["status"] == "PROVIDER_SELECTED" and detail["provider"]["slug"] == winner.profile.slug


# 6. Impossible d'accepter deux propositions pour une même demande
def test_cannot_accept_two_proposals(client_api, make_pro, published_request, send_proposal):
    first, second = make_pro("couturier"), make_pro("couturier")
    one = send_proposal(first, published_request["id"]).data
    two = send_proposal(second, published_request["id"]).data
    assert decide(client_api, one["id"], "accept").status_code == 200

    refused = decide(client_api, two["id"], "accept")
    assert refused.status_code == 400 and refused.data["code"] == "invalid_transition"
    assert Proposal.objects.get(pk=two["id"]).status == "REJECTED"
    assert Proposal.objects.filter(status="ACCEPTED").count() == 1
    assert decide(client_api, one["id"], "accept").status_code == 400  # déjà acceptée


def test_only_the_client_decides(client_api, make_pro, published_request, send_proposal):
    pro, rival = make_pro("couturier"), make_pro("couturier")
    proposal = send_proposal(pro, published_request["id"]).data
    assert decide(pro, proposal["id"], "accept").status_code == 403  # l'auteur n'accepte pas sa propre proposition
    assert decide(rival, proposal["id"], "accept").status_code == 404
    assert decide(rival, proposal["id"], "withdraw").status_code == 404
    assert decide(client_api, proposal["id"], "withdraw").status_code == 403
    assert APIClient().post(f"{URL}{proposal['id']}/accept/").status_code == 401
    assert Proposal.objects.get().status == "PENDING"


def test_expired_proposal_cannot_be_accepted(client_api, make_pro, published_request, send_proposal):
    proposal = send_proposal(make_pro("couturier"), published_request["id"]).data
    Proposal.objects.filter(pk=proposal["id"]).update(valid_until="2020-01-01")
    refused = decide(client_api, proposal["id"], "accept")
    assert refused.status_code == 400
    assert Proposal.objects.get().status == "EXPIRED"
    assert ServiceRequest.objects.get().status == "PUBLISHED"


def test_reject_and_withdraw_notify(client_api, make_pro, published_request, send_proposal):
    rejected_pro, withdrawing_pro = make_pro("couturier"), make_pro("couturier")
    rejected = send_proposal(rejected_pro, published_request["id"]).data
    withdrawn = send_proposal(withdrawing_pro, published_request["id"]).data
    decide(client_api, rejected["id"], "reject")
    decide(withdrawing_pro, withdrawn["id"], "withdraw")
    assert Notification.objects.filter(user=rejected_pro.user, type="PROPOSAL_REJECTED").exists()
    assert Notification.objects.filter(user=client_api.user, title="Proposition retirée").exists()
    assert decide(client_api, rejected["id"], "reject").status_code == 400  # déjà décidée


# Pièce jointe privée
def test_proposal_attachment_is_private(client_api, make_pro, make_user, published_request, send_proposal):
    pro = make_pro("couturier")
    proposal = send_proposal(pro, published_request["id"]).data
    pdf = SimpleUploadedFile("devis.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\n%%EOF", "application/pdf")
    response = pro.post(f"{URL}{proposal['id']}/attachment/", {"file": pdf}, format="multipart")
    assert response.status_code == 200 and response.data["has_attachment"] is True

    path = f"{URL}{proposal['id']}/attachment/"
    assert pro.get(path).status_code == 200
    assert client_api.get(path).status_code == 200
    stranger = APIClient()
    login(stranger, make_user().phone_number)
    assert stranger.get(path).status_code == 404
    assert client_api.post(path, {"file": pdf}, format="multipart").status_code == 403
    bad = SimpleUploadedFile("x.exe", b"MZ", "application/octet-stream")
    assert pro.post(path, {"file": bad}, format="multipart").status_code == 400
    assert pro.delete(path).data["has_attachment"] is False
