"""
Référentiel des rôles de la plateforme (docs/roles-and-permissions.md).

Les codes sont stables : ils sont utilisés par les permissions, le frontend et
les phases suivantes. Les libellés, descriptions et l'activation restent
administrables en base (modèle Role).
"""

from django.db import models


class RoleCode(models.TextChoices):
    CLIENT = "CLIENT", "Client"
    PROFESSIONAL = "PROFESSIONAL", "Professionnel / artisan"
    TRAINER = "TRAINER", "Formateur indépendant"
    LEARNER = "LEARNER", "Apprenant"
    TRAINING_CENTER = "TRAINING_CENTER", "Centre de formation"
    RECRUITER = "RECRUITER", "Entreprise / recruteur"
    VERIFICATION_AGENT = "VERIFICATION_AGENT", "Agent de vérification"
    MODERATOR = "MODERATOR", "Modérateur"
    ADMIN = "ADMIN", "Administrateur"


class AssignmentPolicy(models.TextChoices):
    # Activé immédiatement à la demande de l'utilisateur (demande tracée, approuvée automatiquement).
    SELF_SERVICE = "SELF_SERVICE", "Activation libre"
    # Demande examinée par un administrateur avant activation.
    REQUIRES_APPROVAL = "REQUIRES_APPROVAL", "Soumis à validation"
    # Jamais demandable : attribué uniquement par un administrateur.
    ADMIN_ONLY = "ADMIN_ONLY", "Attribution par un administrateur uniquement"


# Rôle attribué automatiquement à l'inscription publique (et seul rôle attribué).
DEFAULT_ROLE = RoleCode.CLIENT

# Rôles qu'un administrateur ne peut attribuer qu'en étant super-utilisateur.
SUPERUSER_ONLY_ROLES = {RoleCode.ADMIN}

ROLE_DEFINITIONS: list[dict] = [
    {
        "code": RoleCode.CLIENT,
        "name": "Client",
        "description": "Recherche des services et contacte des professionnels.",
        "assignment_policy": AssignmentPolicy.SELF_SERVICE,
        "display_order": 10,
    },
    {
        "code": RoleCode.PROFESSIONAL,
        "name": "Professionnel / artisan",
        "description": "Propose ses services, présente ses réalisations et répond aux demandes.",
        "assignment_policy": AssignmentPolicy.SELF_SERVICE,
        "display_order": 20,
    },
    {
        "code": RoleCode.TRAINER,
        "name": "Formateur indépendant",
        "description": "Propose des formations et accompagne des apprenants.",
        "assignment_policy": AssignmentPolicy.SELF_SERVICE,
        "display_order": 30,
    },
    {
        "code": RoleCode.LEARNER,
        "name": "Apprenant",
        "description": "Recherche et suit des formations, construit son carnet de compétences.",
        "assignment_policy": AssignmentPolicy.SELF_SERVICE,
        "display_order": 40,
    },
    {
        "code": RoleCode.TRAINING_CENTER,
        "name": "Centre de formation",
        "description": "Établissement qui publie des formations et gère des inscriptions.",
        "assignment_policy": AssignmentPolicy.REQUIRES_APPROVAL,
        "display_order": 50,
    },
    {
        "code": RoleCode.RECRUITER,
        "name": "Entreprise / recruteur",
        "description": "Publie des offres d'emploi ou de missions et gère les candidatures.",
        "assignment_policy": AssignmentPolicy.REQUIRES_APPROVAL,
        "display_order": 60,
    },
    {
        "code": RoleCode.VERIFICATION_AGENT,
        "name": "Agent de vérification",
        "description": "Examine les justificatifs et rend des décisions motivées.",
        "assignment_policy": AssignmentPolicy.ADMIN_ONLY,
        "display_order": 70,
    },
    {
        "code": RoleCode.MODERATOR,
        "name": "Modérateur",
        "description": "Traite les signalements et les contenus non conformes.",
        "assignment_policy": AssignmentPolicy.ADMIN_ONLY,
        "display_order": 80,
    },
    {
        "code": RoleCode.ADMIN,
        "name": "Administrateur",
        "description": "Administre les comptes, les rôles et les paramètres de la plateforme.",
        "assignment_policy": AssignmentPolicy.ADMIN_ONLY,
        "display_order": 90,
    },
]
