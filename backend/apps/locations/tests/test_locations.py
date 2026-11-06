import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APIClient

from apps.locations.models import Location

pytestmark = pytest.mark.django_db


def test_only_verified_regions_are_preloaded():
    response = APIClient().get("/api/v1/locations/regions/")
    assert [r["name"] for r in response.data] == ["Centrale", "Kara", "Maritime", "Plateaux", "Savanes"]
    assert Location.objects.filter(location_type="PREFECTURE").count() == 0  # rien d'inventé
    assert set(Location.objects.filter(location_type="REGION").values_list("code", flat=True)) == {
        "TG-M",
        "TG-P",
        "TG-C",
        "TG-K",
        "TG-S",
    }
    assert all("ISO 3166-2:TG" in loc.source for loc in Location.objects.filter(location_type="REGION"))
    assert Location.objects.filter(latitude__isnull=False).count() == 0  # aucune coordonnée inventée


# 17. Sélection de localités (cascade et recherche)
def test_cascading_selection_and_search(togo_locations):
    client = APIClient()
    region = togo_locations["region"]
    prefectures = client.get(f"/api/v1/locations/prefectures/?region={region.pk}").data
    assert [p["name"] for p in prefectures] == ["Préfecture Test"]
    communes = client.get(f"/api/v1/locations/communes/?prefecture={prefectures[0]['id']}").data
    assert [c["name"] for c in communes] == ["Commune Test"]
    children = client.get(f"/api/v1/locations/{communes[0]['id']}/children/").data
    assert children[0]["path_label"] == "Quartier Test, Commune Test, Préfecture Test, Maritime"

    results = client.get("/api/v1/locations/search/?q=prefecture").data
    assert {r["name"] for r in results} == {"Préfecture Test", "Autre Préfecture"}  # accents ignorés
    within = client.get(f"/api/v1/locations/search/?q=test&within={region.pk}").data
    assert {r["name"] for r in within} == {"Préfecture Test", "Commune Test", "Quartier Test"}
    assert client.get("/api/v1/locations/search/?q=a").status_code == 400
    assert client.get("/api/v1/locations/prefectures/").status_code == 400


def test_inactive_locations_are_hidden(togo_locations):
    togo_locations["prefecture"].is_active = False
    togo_locations["prefecture"].save()
    response = APIClient().get(f"/api/v1/locations/prefectures/?region={togo_locations['region'].pk}")
    assert response.data == []


def test_hierarchy_is_enforced():
    region = Location.objects.get(code="TG-M")
    commune = Location(name="Commune hors hiérarchie", location_type="COMMUNE", parent=region)
    with pytest.raises(ValidationError):
        commune.full_clean()


def test_import_locations_command(tmp_path):
    csv_file = tmp_path / "prefectures.csv"
    csv_file.write_text(
        "code,name,location_type,parent_code,latitude,longitude\n"
        "TEST-P1,Préfecture A,PREFECTURE,TG-M,,\n"
        "TEST-C1,Commune A1,COMMUNE,TEST-P1,6.2,1.2\n",
        encoding="utf-8",
    )
    call_command("import_locations", str(csv_file), source="Jeu de test", dry_run=True)
    assert not Location.objects.filter(code="TEST-P1").exists()  # simulation

    call_command("import_locations", str(csv_file), source="Jeu de test")
    commune = Location.objects.get(code="TEST-C1")
    assert commune.parent.code == "TEST-P1" and commune.source == "Jeu de test"
    call_command("import_locations", str(csv_file), source="Jeu de test")  # idempotent
    assert Location.objects.filter(code__startswith="TEST-").count() == 2

    bad = tmp_path / "bad.csv"
    bad.write_text("code,name,location_type,parent_code\nTEST-X,X,COMMUNE,INCONNU\n", encoding="utf-8")
    with pytest.raises(CommandError, match="parent"):
        call_command("import_locations", str(bad), source="Jeu de test")
