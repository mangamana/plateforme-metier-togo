"""
Initialise les rôles de la plateforme (idempotent).

    python manage.py seed_roles            # crée les rôles manquants
    python manage.py seed_roles --sync     # met aussi à jour libellés, descriptions et modes d'attribution

Les rôles sont déjà créés par la migration accounts.0003 ; cette commande sert à les
recréer ou à resynchroniser leurs textes avec apps/accounts/roles.py.
L'activation (is_active) décidée par un administrateur n'est jamais modifiée.
"""

from django.core.management.base import BaseCommand

from apps.accounts.models import Role
from apps.accounts.roles import ROLE_DEFINITIONS


class Command(BaseCommand):
    help = "Crée (et éventuellement resynchronise) les rôles de la plateforme."

    def add_arguments(self, parser):
        parser.add_argument("--sync", action="store_true", help="Met à jour les rôles existants.")

    def handle(self, *args, sync=False, **options):
        created = updated = 0
        for definition in ROLE_DEFINITIONS:
            values = {key: value for key, value in definition.items() if key != "code"}
            role, was_created = Role.objects.get_or_create(code=definition["code"], defaults=values)
            if was_created:
                created += 1
            elif sync:
                for key, value in values.items():
                    setattr(role, key, value)
                role.save()
                updated += 1
        self.stdout.write(
            self.style.SUCCESS(f"Rôles : {created} créé(s), {updated} mis à jour, {Role.objects.count()} au total.")
        )
