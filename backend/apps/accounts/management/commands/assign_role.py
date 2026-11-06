"""
Attribue ou retire un rôle depuis le serveur (amorçage du premier administrateur, dépannage).

    python manage.py assign_role +22890123456 ADMIN
    python manage.py assign_role +22890123456 MODERATOR --revoke

L'action est inscrite au journal de sécurité. Aucun compte n'est créé par cette commande :
créez d'abord le compte (inscription ou `createsuperuser`).
"""

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.accounts.services.roles import grant_role, revoke_role
from apps.accounts.validators import normalize_phone_number


class Command(BaseCommand):
    help = "Attribue (ou retire avec --revoke) un rôle à un utilisateur identifié par son numéro."

    def add_arguments(self, parser):
        parser.add_argument("phone_number")
        parser.add_argument("role_code")
        parser.add_argument("--revoke", action="store_true")
        parser.add_argument("--note", default="Commande assign_role")

    def handle(self, phone_number, role_code, revoke=False, note="", **options):
        phone_number = normalize_phone_number(phone_number)
        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist as exc:
            raise CommandError(f"Aucun compte pour le numéro {phone_number}.") from exc
        try:
            role = Role.objects.get(code=role_code.upper())
        except Role.DoesNotExist as exc:
            codes = ", ".join(Role.objects.values_list("code", flat=True))
            raise CommandError(f"Rôle inconnu « {role_code} ». Rôles disponibles : {codes}.") from exc

        if revoke:
            revoke_role(user, role, note=note)
            self.stdout.write(self.style.SUCCESS(f"Rôle {role.code} retiré à {phone_number}."))
        else:
            grant_role(user, role, note=note)
            self.stdout.write(self.style.SUCCESS(f"Rôle {role.code} attribué à {phone_number}."))
