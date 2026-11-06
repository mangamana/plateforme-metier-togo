# Rapport de phase 3 — Profils, métiers, compétences, portfolio, localisation

**Date :** 2026-10-31 · **Statut :** terminée, en attente de validation avant la phase 4.

## 1. Synthèse

| Élément | Résultat |
|---|---|
| Fondations phases 1–2 | Vérifiées avant de commencer : 3 conteneurs `healthy`, 116 tests réussis, migrations cohérentes |
| Base existante | **Préservée** (migrations additives ; compte administrateur intact) |
| Backend | Opérationnel : profils, référentiels, compétences, expériences, qualifications, langues, portfolio, localités, zones, disponibilité, organisations, formateur, signalements, audit |
| Frontend | Opérationnel : tableau de bord, éditeur en 8 étapes, portfolio, compétences, profil public, formateur, organisation |
| Tests backend | **178 réussis** (Docker, puis hors Docker sous Windows) ; ruff 0 erreur ; OpenAPI valide, 0 avertissement |
| Tests frontend | **63 réussis** (11 fichiers) ; TypeScript 0 erreur ; oxlint 0 avertissement ; build OK (JS initial 190,9 Ko gzip) |
| Parcours réel | API (curl) et navigateur (Edge piloté) : réussis, captures vérifiées, aucun débordement horizontal à 390 px |

## 2. Fonctionnalités réalisées

- **Profil professionnel** (`ProfessionalProfile`) : tous les champs demandés, statuts Brouillon / Publié / Suspendu / Archivé, rôle `PROFESSIONAL` exigé, slug lisible unique, publication sous conditions (téléphone vérifié, intitulé, description courte, métier, région), suspension par l'administration, **complétion transparente** (10 critères pondérés à 100, détail renvoyé par l'API).
- **Référentiel administrable** : 18 catégories, 56 métiers, 96 spécialités, 87 compétences, 7 langues, chargés par migration ; ajout, désactivation et réordonnancement depuis l'admin sans code ; **suggestion de métier manquant** (acceptation ou refus dans l'admin).
- **Compétences sans doublon** : nom normalisé unique, autocomplétion tolérante aux fautes (`pg_trgm`), compétences nouvelles « à examiner », niveaux déclaratifs.
- **Parcours** : expériences, qualifications (statut « Déclarée (non vérifiée) » non modifiable par le titulaire, justificatif **privé**), langues avec niveau.
- **Portfolio** : réalisations publiques ou privées, mise en avant, ordre, image principale, plusieurs photos et une vidéo MP4 ; photos réencodées en WebP **sans métadonnées GPS**, miniatures, allègement côté navigateur.
- **Localités** : arbre hiérarchique extensible (pays → région → préfecture → commune → canton / arrondissement → quartier / village) ; **seuls le Togo et ses 5 régions sont pré-chargés** ; import officiel en un clic (`import_locations`).
- **Localisation et zones** : adresse précise et GPS privés, précision publique choisie par le professionnel (défaut : commune), plusieurs zones d'intervention avec rayon, déplacement et travail à distance.
- **Disponibilité et tarifs** : 4 statuts, message, mode de tarification, fourchette en FCFA (facultative, indicative).
- **Profil public** `/professionnels/{slug}` : n'affiche que le public, des statuts de vérification réels, la mention « niveaux déclarés », signalement pour les utilisateurs connectés.
- **Formateur** et **organisation** (création, modification, logo, couverture, statut de vérification réservé à l'administration).
- **Administration** : catégories, métiers, spécialités, compétences (action « Valider »), langues, localités, suggestions, profils (suspendre / lever), qualifications (vérifier, journalisé), signalements, organisations, portfolio, **journal d'audit** en lecture seule.

## 3. Endpoints opérationnels

Détail : [`profiles.md`](profiles.md) § 6, [`professions-and-skills.md`](professions-and-skills.md) § 6, [`locations.md`](locations.md) § 4, [`portfolio.md`](portfolio.md) § 4.

| Groupe | Routes (préfixe `/api/v1/`) |
|---|---|
| Profils | `profiles/` (POST), `profiles/me/` (GET, PATCH), `profiles/me/publish/`, `unpublish/`, `preview/`, `photos/`, `availability/`, `profiles/{slug}/`, `profiles/{slug}/report/` |
| Éléments | `profiles/me/{skills,experiences,qualifications,languages,service-areas}/` (+ `{id}/`), `qualifications/{id}/document/` |
| Portfolio | `profiles/me/portfolio/` (+ `{id}/`, `{id}/media/`, `media/{id}/`, `set-cover/`, `reorder/`) |
| Métiers | `professions/categories/`, `professions/`, `professions/{id}/`, `professions/{id}/specialties/`, `professions/suggestions/`, `skills/`, `languages/` |
| Localités | `locations/regions/`, `prefectures/`, `communes/`, `search/`, `{id}/`, `{id}/children/` |
| Autres | `trainer-profiles/me/`, `organizations/`, `organizations/me/`, `organizations/me/images/`, `profiles/qualifications/{id}/document/` |

## 4. Tests exécutés

### Backend : 178 réussis

| Fichier | Tests | Exigences du prompt couvertes |
|---|---|---|
| `profiles/test_profiles.py` | 18 | 1 création, 2 refus sans rôle, 3 modification, 4 profil d'autrui impossible, 5 publication, 6 suspendu non publiable, 7 profil public, 8 non-exposition des données privées, 19 disponibilité, 20 complétion |
| `profiles/test_profile_items.py` | 11 | 9 compétences, 10 expériences, 11 qualifications, 12 documents privés (stockage, accès, audit), 13 image autorisée (EXIF supprimé), 18 zones multiples, langues, signalements |
| `portfolios/test_portfolio.py` | 17 | 13 images, 14 fichiers interdits (exe, php, html, faux jpg, jpg renommé png, vide, trop gros, corrompu), 15 réalisation, 16 permissions, vidéo, image principale, ordre |
| `locations/test_locations.py` | 5 | 17 sélection en cascade, recherche, hiérarchie, import (simulation, idempotence, erreurs) ; aucune donnée inventée |
| `professions/test_referential.py` | 7 | 18 catégories dans l'ordre, filtres, désactivation, ajout sans code, autocomplétion, unicité, suggestions |
| `organizations/test_organizations.py` | 4 | 21 organisations (rôles, téléphone, isolement, audit) |
| Phases 1–2 | 116 | Régression complète |

### Frontend : 63 réussis

12 nouveaux tests (`professional.test.tsx`) : 22 routes protégées, rôle manquant sans appel API, création du profil, tableau de bord à partir de données réelles, disponibilité, éditeur (validation, enregistrement progressif), localités en cascade, compétences (recherche, ajout, suppression), portfolio (création, téléversement, suppression confirmée), profil public (statuts réels, introuvable), organisation. Un test existant a été adapté (lien « Ouvrir mon espace professionnel »).

### Parcours réels

| Vérification | Résultat |
|---|---|
| Création → mise à jour → photo avec GPS → réalisation + média → publication (API réelle) | 65 % de complétion, publié |
| Profil public : adresse précise, quartier, téléphone du compte, coordonnées | **aucune fuite** |
| Photo servie : format, EXIF | WebP 1 600 × 1 200, **aucune métadonnée** |
| `Content-Type` des médias | `image/webp` (anomalie corrigée, voir § 6) |
| Navigateur : connexion, tableau de bord, éditeur (étapes 2 et 6), portfolio, profil public | réussis, miniature réellement affichée |

## 5. Fichiers

**Créés (backend)** : apps `administration`, `locations`, `professions`, `profiles`, `portfolios`, `organizations` (modèles, services, serializers, vues, URL, admin, migrations, tests) ; `apps/core/files.py` ; `locations/management/commands/import_locations.py`.
**Créés (frontend)** : `modules/professional/*` (api, labels, gestionnaires, 6 étapes, 5 pages), `modules/referentials/api.ts`, `modules/organizations/OrganizationPage.tsx`, composants `ProgressBar`, `ImageUploadField`, `TextArea`/`Checkbox`, utilitaires `compressImage`, `format`, hook `useDebouncedValue`, types `profile.ts`, fixtures et tests.
**Créés (docs)** : `phase-3.md`, `profiles.md`, `professions-and-skills.md`, `portfolio.md`, `locations.md`, `media-storage.md`.
**Modifiés** : `requirements/base.txt` (+ Pillow), `config/settings/{base,test}.py`, `config/urls.py`, `core/apps.py` (types MIME), `.env.example` / `.env`, `.gitignore`, `.dockerignore`, `routes.tsx`, `paths.ts`, `roleSpaces.ts`, `DashboardPage.tsx`, `session.test.tsx`, `README.md`, `decisions-techniques.md` (DT-56 à DT-70), `roadmap.md`.

## 6. Difficultés rencontrées et corrections

| Difficulté | Correction |
|---|---|
| Catégories renvoyées dans le désordre | Django n'applique pas `Meta.ordering` avec un agrégat : tri explicite |
| Médias servis en `application/octet-stream` (WebP inconnu de l'image Docker) | Types MIME enregistrés au démarrage |
| 37 avertissements OpenAPI faisant échouer `check --deploy` | Annotations de type, garde `swagger_fake_view`, enums nommés |
| Formulaire « métier manquant » imbriqué dans un autre formulaire (HTML invalide) | Sorti du formulaire principal |
| Page « Mon organisation » : message de confirmation perdu après création | Formulaire non remonté après création |
| Appels API inutiles (403 journalisés) sans rôle Professionnel | La requête du profil n'est lancée qu'avec le rôle |
| Mise en page : badge étiré, grille de réalisations étirée, bouton d'en-tête sur deux lignes | Corrigés d'après les captures |
| Erreurs massives en lançant la suite backend dans Docker **et** sous Windows en parallèle | Même base de test partagée : à lancer l'une après l'autre (documenté) |
| Scripts Python avec accents sous Windows | Écriture via fichiers UTF-8 |

## 7. Non réalisé ou partiel

| Élément | Situation |
|---|---|
| **Préfectures, communes, quartiers** | **Non chargés** : aucune source officielle fournie (décision D-11). Import prêt ; saisie libre en attendant |
| Recherche de professionnels | Non demandée dans ce prompt ; reste à faire |
| GeoDjango, calculs de distance, carte | Reportés (coordonnées stockées, privées) |
| Stockage S3, Redis, Celery | Non configurés ; fichiers sur disque (voir `media-storage.md`) |
| Vérification des qualifications / identités par agents | Seulement via l'administration Django (phase 7 : flux complet) |
| Page publique d'organisation et de formateur, multi-membres | Non faits (hors périmètre) |
| Contenus légaux (CGU, confidentialité) | Toujours à rédiger |
| `PlatformSetting` (identité administrable) | Reporté |
| Nettoyage des fichiers orphelins après suppression de compte | À prévoir |

## 8. Limites techniques

Traitement d'images synchrone ; pas d'antivirus ; vidéos non transcodées ni limitées en durée ; PDF et MP4 stockés tels quels ; affichage de `/media/` par Django en développement seulement ; limitation de débit propre à chaque processus (cache mémoire).

## 9. Variables d'environnement nouvelles

`PRIVATE_MEDIA_ROOT`, `MAX_IMAGE_UPLOAD_MB`, `MAX_VIDEO_UPLOAD_MB`, `MAX_DOCUMENT_UPLOAD_MB`, `IMAGE_MAX_DIMENSION`, `IMAGE_THUMBNAIL_DIMENSION`, `PORTFOLIO_VIDEO_ENABLED`, `PORTFOLIO_MAX_ITEMS`, `PORTFOLIO_MAX_MEDIA_PER_ITEM`, `THROTTLE_UPLOAD_RATE`, `THROTTLE_SUGGESTION_RATE`, `THROTTLE_REPORT_RATE` (toutes dans `.env.example`).

## 10. Commandes PowerShell

```powershell
cd C:\Users\DELL\Desktop\PLATEFORME-METIERS-TOGO
docker compose up -d --build                              # démarre tout ; les migrations et données initiales s'appliquent seules
docker compose exec backend python manage.py migrate      # (manuel) migrations
docker compose exec backend python manage.py createsuperuser   # administrateur (mot de passe saisi de façon interactive)
docker compose exec backend python manage.py import_locations <fichier.csv> --source "<source>"   # localités officielles

# Tests (l'un APRÈS l'autre, pas en parallèle)
docker compose exec backend pytest
cd frontend; npm test; npm run typecheck; npm run lint; cd ..
```

Pages : http://localhost:5173/espace-professionnel · `/espace-professionnel/profil` · `/espace-professionnel/portfolio` · `/espace-professionnel/competences` · `/professionnels/{slug}` · `/espace-formateur/profil` · `/mon-organisation` · administration http://localhost:8010/admin/. Pour accéder à l'espace professionnel : s'inscrire, vérifier le téléphone (code de test affiché en développement), puis activer le rôle « Professionnel » dans `/mon-espace`.

## 11. Prochaine étape

Phase 4 — demandes de services, devis, messagerie, notifications, avis, **et recherche de professionnels** (à confirmer). Décisions utiles : **D-11** (source officielle des localités), **D-17** (métiers prioritaires), **D-08**, **D-04** (SMS).
