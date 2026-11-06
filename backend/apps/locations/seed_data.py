"""
Données géographiques initiales VÉRIFIÉES (utilisées par la migration 0002).

Seuls le pays et ses 5 régions sont pré-chargés, avec les codes ISO 3166-2:TG.
Les préfectures, communes, cantons et quartiers ne sont pas inventés : ils s'importent
depuis une source officielle avec `python manage.py import_locations` (docs/locations.md).
"""

COUNTRY = {"code": "TG", "name": "Togo", "slug": "togo", "source": "ISO 3166-1"}

REGIONS_SOURCE = "ISO 3166-2:TG — subdivisions de premier niveau (5 régions)"
REGIONS = [
    ("TG-M", "Maritime", "maritime"),
    ("TG-P", "Plateaux", "plateaux"),
    ("TG-C", "Centrale", "centrale"),
    ("TG-K", "Kara", "kara"),
    ("TG-S", "Savanes", "savanes"),
]
