"""
Données initiales de la phase 2.

- Crée les 9 rôles de la plateforme s'ils n'existent pas (idempotent ; ne modifie pas
  un rôle déjà présent, qu'un administrateur a pu ajuster).
- Pour les comptes créés avant cette migration, reprend date_joined comme created_at.

Les définitions sont recopiées ici (et non importées) : une migration doit rester
stable même si apps/accounts/roles.py évolue. La commande `seed_roles` permet de
resynchroniser les libellés ensuite.
"""

from django.db import migrations
from django.db.models import F

ROLES = [
    ("CLIENT", "Client", "Recherche des services et contacte des professionnels.", "SELF_SERVICE", 10),
    (
        "PROFESSIONAL",
        "Professionnel / artisan",
        "Propose ses services, présente ses réalisations et répond aux demandes.",
        "SELF_SERVICE",
        20,
    ),
    ("TRAINER", "Formateur indépendant", "Propose des formations et accompagne des apprenants.", "SELF_SERVICE", 30),
    (
        "LEARNER",
        "Apprenant",
        "Recherche et suit des formations, construit son carnet de compétences.",
        "SELF_SERVICE",
        40,
    ),
    (
        "TRAINING_CENTER",
        "Centre de formation",
        "Établissement qui publie des formations et gère des inscriptions.",
        "REQUIRES_APPROVAL",
        50,
    ),
    (
        "RECRUITER",
        "Entreprise / recruteur",
        "Publie des offres d'emploi ou de missions et gère les candidatures.",
        "REQUIRES_APPROVAL",
        60,
    ),
    (
        "VERIFICATION_AGENT",
        "Agent de vérification",
        "Examine les justificatifs et rend des décisions motivées.",
        "ADMIN_ONLY",
        70,
    ),
    ("MODERATOR", "Modérateur", "Traite les signalements et les contenus non conformes.", "ADMIN_ONLY", 80),
    (
        "ADMIN",
        "Administrateur",
        "Administre les comptes, les rôles et les paramètres de la plateforme.",
        "ADMIN_ONLY",
        90,
    ),
]


def seed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name, description, policy, order in ROLES:
        Role.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": description,
                "assignment_policy": policy,
                "display_order": order,
            },
        )


def backfill_created_at(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.update(created_at=F("date_joined"))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_phase2_roles_otp_security")]

    operations = [
        migrations.RunPython(seed_roles, migrations.RunPython.noop),
        migrations.RunPython(backfill_created_at, migrations.RunPython.noop),
    ]
