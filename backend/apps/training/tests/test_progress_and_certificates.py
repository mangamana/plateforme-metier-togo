import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.training.models import AcquiredSkill, ModuleProgress, TrainingCertificate

pytestmark = pytest.mark.django_db
T = "/api/v1/trainings/"
A = "/api/v1/training-applications/"
P = "/api/v1/training-progress/"


def add_module(api, training_id, **overrides):
    data = {"title": "Prise de mesures", "status": "AVAILABLE", **overrides}
    response = api.post(f"{T}{training_id}/modules/", data, format="json")
    assert response.status_code == 201, response.content
    return response.data


def mark(api, application_id, module_id, completed=True):
    return api.post(P, {"application": application_id, "module": module_id, "completed": completed}, format="json")


# --- Modules ----------------------------------------------------------------
def test_modules_are_created_in_order_and_reordered(trainer_api, published_training):
    one = add_module(trainer_api, published_training["id"], title="Mesures")
    two = add_module(trainer_api, published_training["id"], title="Coupe")
    assert (one["position"], two["position"]) == (1, 2)
    url = f"{T}{published_training['id']}/modules/"
    reordered = trainer_api.post(url + "reorder/", {"ids": [two["id"], one["id"]]}, format="json")
    assert [m["title"] for m in reordered.data] == ["Coupe", "Mesures"]
    assert (
        trainer_api.post(url + "reorder/", {"ids": [two["id"]]}, format="json").status_code == 400
    )  # liste incomplète


def test_module_permissions_and_visibility(trainer_api, other_trainer_api, accepted_learner, published_training):
    draft = add_module(trainer_api, published_training["id"], title="Brouillon", status="DRAFT")
    visible = add_module(trainer_api, published_training["id"], title="Visible")
    assert (
        other_trainer_api.post(
            f"{T}{published_training['id']}/modules/", {"title": "Intrus"}, format="json"
        ).status_code
        == 404
    )
    assert (
        accepted_learner["api"]
        .post(f"{T}{published_training['id']}/modules/", {"title": "Intrus"}, format="json")
        .status_code
        == 404
    )
    learner_view = accepted_learner["api"].get(f"{T}{published_training['id']}/modules/").data
    assert [m["title"] for m in learner_view] == ["Visible"]  # le brouillon reste invisible pour l'apprenant
    assert len(trainer_api.get(f"{T}{published_training['id']}/modules/").data) == 2
    assert (
        other_trainer_api.patch(f"/api/v1/training-modules/{visible['id']}/", {"title": "x"}, format="json").status_code
        == 404
    )
    assert draft["status"] == "DRAFT"


def test_new_module_notifies_accepted_learners(trainer_api, accepted_learner, published_training):
    add_module(trainer_api, published_training["id"], title="Module annoncé")
    assert Notification.objects.filter(user=accepted_learner["api"].user, type="TRAINING_MODULE").count() == 1
    add_module(trainer_api, published_training["id"], title="Module caché", status="DRAFT")
    assert Notification.objects.filter(type="TRAINING_MODULE").count() == 1


def test_stranger_cannot_list_modules(make_learner, published_training):
    assert make_learner().get(f"{T}{published_training['id']}/modules/").status_code == 404


# --- Progression ------------------------------------------------------------
def test_progress_is_real_never_fake(trainer_api, running_training):
    app_id, training_id = running_training["application_id"], running_training["training_id"]
    api = running_training["api"]
    assert api.get(f"{P}?application={app_id}").data["progress"] == {"completed": 0, "total": 0, "percentage": None}
    one = add_module(trainer_api, training_id, title="Mesures")
    two = add_module(trainer_api, training_id, title="Coupe")
    add_module(trainer_api, training_id, title="Brouillon non compté", status="DRAFT")
    assert api.get(f"{P}?application={app_id}").data["progress"]["percentage"] == 0
    assert mark(trainer_api, app_id, one["id"]).data["progress"] == {"completed": 1, "total": 2, "percentage": 50}
    assert mark(trainer_api, app_id, one["id"]).data["progress"]["completed"] == 1  # idempotent
    assert mark(trainer_api, app_id, two["id"]).data["progress"]["percentage"] == 100
    assert mark(trainer_api, app_id, two["id"], completed=False).data["progress"]["percentage"] == 50
    seen = api.get(f"{P}?application={app_id}").data
    assert [m["completed"] for m in seen["modules"]] == [True, False]
    assert api.get(A).data["results"][0]["progress"]["percentage"] == 50


def test_progress_rules(trainer_api, other_trainer_api, accepted_learner, published_training):
    app_id, training_id = accepted_learner["application_id"], accepted_learner["training_id"]
    module = add_module(trainer_api, training_id)
    # la formation n'a pas démarré
    assert mark(trainer_api, app_id, module["id"]).status_code == 400
    trainer_api.post(f"{T}{training_id}/start/")
    assert mark(accepted_learner["api"], app_id, module["id"]).status_code == 404  # l'apprenant ne se valide pas seul
    assert mark(other_trainer_api, app_id, module["id"]).status_code == 404
    draft = add_module(trainer_api, training_id, title="Pas prêt", status="DRAFT")
    assert mark(trainer_api, app_id, draft["id"]).status_code == 400
    assert mark(trainer_api, app_id, module["id"]).status_code == 200
    # un module déjà suivi ne peut plus être supprimé
    assert trainer_api.delete(f"/api/v1/training-modules/{module['id']}/").status_code == 400
    assert ModuleProgress.objects.count() == 1


def test_complete_module_for_everyone(trainer_api, running_training, make_learner):
    module = add_module(trainer_api, running_training["training_id"])
    response = trainer_api.post(f"/api/v1/training-modules/{module['id']}/complete/")
    assert response.status_code == 200 and response.data["updated"] == 1
    assert trainer_api.post(f"/api/v1/training-modules/{module['id']}/complete/").data["updated"] == 0


# --- Séances et présences ---------------------------------------------------
def test_attendance(trainer_api, running_training, make_learner):
    training_id, app_id = running_training["training_id"], running_training["application_id"]
    session = trainer_api.post(
        f"{T}{training_id}/sessions/", {"date": timezone.localdate().isoformat(), "title": "Séance 1"}, format="json"
    )
    assert session.status_code == 201
    saved = trainer_api.post(
        "/api/v1/training-attendance/",
        {"session": session.data["id"], "records": [{"application": app_id, "status": "LATE"}]},
        format="json",
    )
    assert saved.status_code == 200 and saved.data["saved"] == 1
    trainer_api.post(
        "/api/v1/training-attendance/",
        {"session": session.data["id"], "records": [{"application": app_id, "status": "PRESENT"}]},
        format="json",
    )
    listing = trainer_api.get(f"/api/v1/training-attendance/?session={session.data['id']}").data["results"]
    assert [row["status"] for row in listing] == ["PRESENT"]  # mise à jour, pas de doublon
    assert running_training["api"].get(f"{P}?application={app_id}").data["attendance"]["present"] == 1
    # un apprenant non accepté ne peut pas être pointé
    foreign = make_learner()
    assert (
        foreign.post(
            "/api/v1/training-attendance/",
            {"session": session.data["id"], "records": [{"application": app_id, "status": "PRESENT"}]},
            format="json",
        ).status_code
        == 404
    )
    assert (
        running_training["api"]
        .post(
            "/api/v1/training-attendance/",
            {"session": session.data["id"], "records": [{"application": app_id, "status": "PRESENT"}]},
            format="json",
        )
        .status_code
        == 404
    )


def test_attendance_not_for_online_trainings(trainer_api, training_payload):
    created = trainer_api.post(
        T, training_payload(title="Formation 100 % en ligne", modality="ONLINE"), format="json"
    ).data
    response = trainer_api.post(
        f"{T}{created['id']}/sessions/", {"date": timezone.localdate().isoformat()}, format="json"
    )
    assert response.status_code == 400


# --- Compétences acquises ---------------------------------------------------
def test_validate_completion_and_skills(trainer_api, running_training, skills):
    app_id = running_training["application_id"]
    complete = trainer_api.post(
        f"{A}{app_id}/complete/", {"skills": [{"skill": skills[0].pk, "level": "INTERMEDIATE"}]}, format="json"
    )
    assert complete.status_code == 200 and complete.data["completed_at"]
    assert [s["skill_name"] for s in complete.data["acquired_skills"]] == [skills[0].name]
    mine = running_training["api"].get("/api/v1/acquired-skills/").data
    assert mine[0]["level"] == "INTERMEDIATE" and mine[0]["training_title"] and mine[0]["is_public"] is False
    assert Notification.objects.filter(user=running_training["api"].user, title="Fin de formation validée").count() == 1
    # compétence non enseignée : refusée
    not_taught = trainer_api.post(f"{A}{app_id}/complete/", {"skills": [{"skill": skills[2].pk}]}, format="json")
    assert not_taught.status_code == 400 and "skills" in not_taught.data["fields"]
    # revalider ajoute / met à jour sans doublon
    trainer_api.post(
        f"{A}{app_id}/complete/",
        {"skills": [{"skill": skills[0].pk, "level": "ADVANCED"}, {"skill": skills[1].pk}]},
        format="json",
    )
    assert AcquiredSkill.objects.count() == 2
    assert Notification.objects.filter(title="Fin de formation validée").count() == 1


def test_skills_only_for_accepted_learners_of_my_trainings(
    other_trainer_api, learner_api, trainer_api, published_training, apply, skills
):
    application = apply(learner_api, published_training["id"]).data
    assert (
        trainer_api.post(f"{A}{application['id']}/complete/", {"skills": []}, format="json").status_code == 400
    )  # pas accepté
    assert other_trainer_api.post(f"{A}{application['id']}/complete/", {"skills": []}, format="json").status_code == 404
    assert learner_api.post(f"{A}{application['id']}/complete/", {"skills": []}, format="json").status_code == 404


def test_acquired_skills_are_private_until_the_learner_publishes_them(
    api_client, trainer_api, running_training, skills, make_pro
):
    app_id = running_training["application_id"]
    trainer_api.post(f"{A}{app_id}/complete/", {"skills": [{"skill": skills[0].pk}]}, format="json")
    learner = running_training["api"]
    skill_id = learner.get("/api/v1/acquired-skills/").data[0]["id"]
    # le profil public d'un apprenant qui est aussi professionnel
    from apps.accounts.models import Role
    from apps.accounts.roles import RoleCode
    from apps.accounts.services.roles import grant_role

    grant_role(learner.user, Role.objects.get(code=RoleCode.PROFESSIONAL))
    assert learner.post("/api/v1/profiles/").status_code == 201
    from apps.locations.models import Location
    from apps.professions.models import Profession

    learner.patch(
        "/api/v1/profiles/me/",
        {
            "professional_title": "Couturier",
            "short_description": "Apprenti",
            "main_profession": Profession.objects.get(slug="couturier-couturiere").pk,
            "region": Location.objects.get(code="TG-M").pk,
        },
        format="json",
    )
    assert learner.post("/api/v1/profiles/me/publish/").status_code == 200
    slug = learner.get("/api/v1/profiles/me/").data["slug"]
    assert api_client.get(f"/api/v1/profiles/{slug}/").data["acquired_skills"] == []
    assert learner.patch(f"/api/v1/acquired-skills/{skill_id}/", {"is_public": True}, format="json").status_code == 200
    public = api_client.get(f"/api/v1/profiles/{slug}/").data["acquired_skills"]
    assert public[0]["skill"] == skills[0].name and public[0]["training"]
    assert (
        trainer_api.patch(f"/api/v1/acquired-skills/{skill_id}/", {"is_public": False}, format="json").status_code
        == 404
    )


# --- Attestations -----------------------------------------------------------
def issue(api, application_id):
    return api.post("/api/v1/training-certificates/", {"application": application_id}, format="json")


def test_certificate_requires_validated_completion(trainer_api, running_training):
    refused = issue(trainer_api, running_training["application_id"])
    assert refused.status_code == 400 and refused.data["code"] == "completion_not_validated"
    assert TrainingCertificate.objects.count() == 0


def test_certificate_lifecycle(api_client, trainer_api, other_trainer_api, running_training, skills, make_learner):
    app_id, learner = running_training["application_id"], running_training["api"]
    trainer_api.post(
        f"{A}{app_id}/complete/", {"skills": [{"skill": skills[0].pk, "level": "BEGINNER"}]}, format="json"
    )
    assert issue(learner, app_id).status_code == 404  # l'apprenant ne se délivre pas son attestation
    assert issue(other_trainer_api, app_id).status_code == 404

    created = issue(trainer_api, app_id)
    assert created.status_code == 201, created.content
    code = created.data["code"]
    assert code.startswith("ART-") and len(code) == 15
    assert created.data["snapshot"]["skills"][0]["name"] == skills[0].name
    assert issue(trainer_api, app_id).status_code == 409  # une seule attestation par apprenant
    assert Notification.objects.filter(user=learner.user, type="TRAINING_CERTIFICATE").count() == 1

    # téléchargement : l'apprenant concerné et le formateur, personne d'autre
    mine = learner.get("/api/v1/training-certificates/").data
    assert len(mine) == 1 and mine[0]["is_valid"] is True
    pdf = learner.get(f"/api/v1/training-certificates/{created.data['id']}/download/")
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    assert pdf["Cache-Control"] == "private, no-store" and f"attestation-{code}.pdf" in pdf["Content-Disposition"]
    assert trainer_api.get(f"/api/v1/training-certificates/{created.data['id']}/download/").status_code == 200
    assert make_learner().get(f"/api/v1/training-certificates/{created.data['id']}/download/").status_code == 404
    assert api_client.get(f"/api/v1/training-certificates/{created.data['id']}/download/").status_code == 401
    assert other_trainer_api.get(f"/api/v1/training-certificates/{created.data['id']}/download/").status_code == 404

    # vérification publique, sans connexion
    verified = APIClient().get(f"/api/v1/training-certificates/verify/{code}/")
    assert verified.status_code == 200 and verified.data["valid"] is True
    assert verified.data["learner_name"] == "Ama Dosseh" and verified.data["training_title"]
    assert "ni un diplôme ni une certification reconnue par l'État" in verified.data["notice"]
    assert (
        APIClient().get(f"/api/v1/training-certificates/verify/{code.lower()}/").status_code == 200
    )  # insensible à la casse
    unknown = APIClient().get("/api/v1/training-certificates/verify/ART-ZZZZZ-ZZZZZ/")
    assert unknown.status_code == 404 and unknown.data["code"] == "certificate_not_found"


def test_snapshot_does_not_change_and_revocation_is_visible(trainer_api, running_training, make_user):
    from apps.training import services

    app_id = running_training["application_id"]
    trainer_api.post(f"{A}{app_id}/complete/", {"skills": []}, format="json")
    created = issue(trainer_api, app_id).data
    trainer_api.patch(
        f"{T}{running_training['training_id']}/", {"program": "Programme modifié après la délivrance."}, format="json"
    )
    certificate = TrainingCertificate.objects.get()
    assert certificate.snapshot["training_title"] == "Initiation à la couture sur mesure"
    services.revoke_certificate(certificate, make_user(is_staff=True, is_superuser=True), "Erreur d'identité")
    verified = APIClient().get(f"/api/v1/training-certificates/verify/{created['code']}/").data
    assert verified["valid"] is False and verified["revoked_at"]
    pdf = running_training["api"].get(f"/api/v1/training-certificates/{created['id']}/download/")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_pdf_states_it_is_not_an_official_diploma(trainer_api, running_training):
    from apps.training.pdf import NOTICE

    assert "ni un diplôme, ni une certification reconnue par l'État" in NOTICE


def test_full_flow_training_completed(trainer_api, running_training):
    training_id = running_training["training_id"]
    done = trainer_api.post(f"{T}{training_id}/complete/")
    assert done.status_code == 200 and done.data["status"] == "COMPLETED"
    assert Notification.objects.filter(user=running_training["api"].user, title="Formation terminée").exists()
    assert trainer_api.post(f"{T}{training_id}/complete/").status_code == 400
    # la validation de fin de formation et l'attestation restent possibles après la clôture
    app_id = running_training["application_id"]
    assert trainer_api.post(f"{A}{app_id}/complete/", {"skills": []}, format="json").status_code == 200
    assert issue(trainer_api, app_id).status_code == 201
