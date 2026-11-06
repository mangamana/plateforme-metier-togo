# Localités

> Phase 3 — `backend/apps/locations`.

## 1. Structure

Modèle unique `Location`, organisé en arbre (`parent`) et extensible à d'autres pays (`country_code`) :

| Type | Parent autorisé |
|---|---|
| Pays (`COUNTRY`) | — |
| Région (`REGION`) | Pays |
| Préfecture (`PREFECTURE`) | Région |
| Commune (`COMMUNE`) | Préfecture |
| Canton (`CANTON`) | Préfecture ou commune |
| Arrondissement (`DISTRICT`) | Commune |
| Quartier (`QUARTER`) | Commune, canton ou arrondissement |
| Village (`VILLAGE`) | Commune, canton ou préfecture |

Champs : nom, slug (unique par parent), type, parent, code pays, **code officiel** (unique : ISO 3166-2, P-code…), latitude/longitude **facultatives**, **source de la donnée**, actif. La hiérarchie est contrôlée (`clean()`), une localité référencée n'est pas supprimable (désactivation).

## 2. Données pré-chargées : uniquement ce qui est vérifié

| Données | Source |
|---|---|
| Togo (`TG`) | ISO 3166-1 |
| 5 régions : Maritime (`TG-M`), Plateaux (`TG-P`), Centrale (`TG-C`), Kara (`TG-K`), Savanes (`TG-S`) | ISO 3166-2:TG |

**Aucune préfecture, commune, canton ou quartier n'est pré-chargé, et aucune coordonnée n'est inventée.** La source officielle demandée en phase 0 (décision **D-11**) n'a pas encore été fournie. En attendant, l'interface l'indique et le professionnel précise son quartier ou village en saisie libre (`locality_details`).

## 3. Importer le découpage officiel

```powershell
# Fichier CSV UTF-8 : code,name,location_type,parent_code[,latitude,longitude]
docker compose cp .\prefectures.csv backend:/tmp/prefectures.csv
docker compose exec backend python manage.py import_locations /tmp/prefectures.csv --source "Nom de la source officielle, année" --dry-run
docker compose exec backend python manage.py import_locations /tmp/prefectures.csv --source "Nom de la source officielle, année"
```

- `--source` est **obligatoire** (traçabilité) ; `--dry-run` vérifie sans enregistrer.
- Idempotent : une ligne existante (même `code`) est mise à jour.
- Tout ou rien : la moindre erreur (parent inconnu, type invalide, hiérarchie incohérente) annule l'import et indique la ligne.
- Les parents doivent exister (régions `TG-M`… déjà présentes) ou être définis plus haut dans le fichier.
- Les coordonnées ne sont à renseigner que si la source les fournit.

Les localités peuvent aussi être saisies une à une dans l'administration (`/admin/locations/location/`).

## 4. API (publique)

| Route | Paramètres |
|---|---|
| `GET /locations/regions/` | `country` (défaut TG) |
| `GET /locations/prefectures/` | `region` (obligatoire) |
| `GET /locations/communes/` | `prefecture` (obligatoire) |
| `GET /locations/{id}/children/` | cantons, arrondissements, quartiers, villages |
| `GET /locations/{id}/` | — |
| `GET /locations/search/` | `q` (≥ 2 car., accents ignorés), `type`, `within` (limiter à une localité), 20 résultats |

## 5. Localisation du professionnel et confidentialité

- Région → préfecture → commune → quartier (cohérence vérifiée par l'API), quartier ou village en saisie libre, adresse précise **privée**, position GPS **privée** et facultative (bouton « Utiliser ma position actuelle », avec l'autorisation du navigateur).
- Le professionnel choisit ce que le public voit : région, préfecture, **commune (défaut)** ou quartier. Le profil public n'affiche jamais un niveau plus précis.
- Zones d'intervention (`ServiceArea`) : plusieurs localités, rayon facultatif (1–300 km), déplacement chez le client, travail à distance.

## 6. PostGIS

L'extension PostGIS est installée et vérifiée dans la base (`/api/v1/health/db/`). Les coordonnées sont stockées en décimales (`latitude`/`longitude`) : **aucune recherche par distance n'existe encore**. GeoDjango (GDAL) sera activé avec la recherche géographique ; l'activer maintenant aurait cassé l'exécution du backend hors Docker sous Windows sans aucun bénéfice dans cette phase.
