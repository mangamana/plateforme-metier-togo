"""
Importe des localités depuis un fichier CSV issu d'une source officielle (idempotent).

    python manage.py import_locations chemin/vers/fichier.csv --source "Nom de la source, année"
    python manage.py import_locations fichier.csv --source "..." --dry-run

Colonnes attendues (en-tête obligatoire, séparateur virgule, UTF-8) :
    code,name,location_type,parent_code[,latitude,longitude]

- `code` : identifiant officiel unique (ex. P-code) ; sert à la mise à jour et au rattachement.
- `parent_code` : code du parent, déjà en base ou défini plus haut dans le fichier
  (les régions du Togo existent déjà : TG-M, TG-P, TG-C, TG-K, TG-S).
- `location_type` : PREFECTURE, COMMUNE, CANTON, DISTRICT, QUARTER, VILLAGE.
Aucune ligne n'est créée sans parent valide ; l'import est annulé en cas d'erreur.
"""

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.locations.models import Location, LocationType

REQUIRED_COLUMNS = {"code", "name", "location_type", "parent_code"}


def _coordinate(value: str):
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"coordonnée invalide « {value} »") from exc


class Command(BaseCommand):
    help = "Importe des localités (préfectures, communes, quartiers…) depuis un CSV de source officielle."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--source", required=True, help="Source officielle des données (obligatoire).")
        parser.add_argument("--dry-run", action="store_true", help="Vérifie le fichier sans rien enregistrer.")

    def handle(self, csv_path, source, dry_run=False, **options):
        path = Path(csv_path)
        if not path.exists():
            raise CommandError(f"Fichier introuvable : {path}")

        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise CommandError(f"Colonnes manquantes : {', '.join(sorted(missing))}")
            rows = list(reader)

        created = updated = 0
        # Tout ou rien : une erreur annule l'import complet.
        with transaction.atomic():
            for line, row in enumerate(rows, start=2):
                try:
                    was_created = self._import_row(row, source)
                except (ValueError, ValidationError) as exc:
                    raise CommandError(f"Ligne {line} : {exc}") from exc
                created += was_created
                updated += not was_created
            if dry_run:
                transaction.set_rollback(True)

        prefix = "[SIMULATION] " if dry_run else ""
        self.stdout.write(self.style.SUCCESS(f"{prefix}{created} localité(s) créée(s), {updated} mise(s) à jour."))

    def _import_row(self, row: dict, source: str) -> bool:
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        location_type = (row.get("location_type") or "").strip().upper()
        parent_code = (row.get("parent_code") or "").strip()
        if not code or not name:
            raise ValueError("code et name sont obligatoires")
        if location_type not in LocationType.values or location_type == LocationType.COUNTRY:
            raise ValueError(f"type « {location_type} » non pris en charge")
        parent = Location.objects.filter(code=parent_code).first()
        if parent is None:
            raise ValueError(f"parent « {parent_code} » introuvable")

        location = Location.objects.filter(code=code).first() or Location(code=code)
        created = location.pk is None
        location.name = name
        location.slug = slugify(name)[:140]
        location.location_type = location_type
        location.parent = parent
        location.country_code = parent.country_code
        location.latitude = _coordinate((row.get("latitude") or "").strip())
        location.longitude = _coordinate((row.get("longitude") or "").strip())
        location.source = source[:255]
        location.full_clean()
        location.save()
        return created
