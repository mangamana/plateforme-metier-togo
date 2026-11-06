# Rapport de phase 1 — Fondations techniques

**Date :** 2026-10-31 · **Statut :** terminée, en attente de validation avant la phase 2.

## 1. Synthèse

| Élément | Résultat |
|---|---|
| Backend | **Opérationnel** — Django 5.2.18 + DRF 3.18.3, conteneur `healthy` |
| Frontend | **Opérationnel** — React 19 + Vite 8, conteneur `healthy`, build de production valide |
| PostgreSQL | **Opérationnel** — PostgreSQL 17 + PostGIS 3.5, encodage UTF-8, volume persistant |
| API | **Opérationnelle** — `/api/v1/health/`, `/api/v1/health/db/`, `/api/v1/docs/`, `/api/v1/schema/` |
| Docker | **Opérationnel** — 3 services `healthy`, ordre de démarrage garanti, redémarrage automatique vérifié |
| Tests backend | **29 / 29 réussis** (dans Docker et hors Docker sous Windows) ; ruff : 0 erreur |
| Tests frontend | **25 / 25 réussis** (exécutés deux fois) ; TypeScript : 0 erreur ; oxlint : 0 avertissement |
| Tests infrastructure | **Réussis** (détail § 5) |

## 2. Fonctionnalités réalisées

### Backend (`backend/`)
- Configuration par environnement : `config/settings/{base,development,production,test}.py`, lecture du `.env` racine (django-environ). Aucun secret dans le code.
- `production.py` refuse de démarrer si `DEBUG=True`, si `ALLOWED_HOSTS` est vide ou si la clé secrète est faible ; `manage.py check --deploy` passe sans avertissement (HSTS preload volontairement différé, D-19).
- PostgreSQL via `DATABASE_URL` **ou** variables `POSTGRES_*` ; délai de connexion 5 s ; vérification de connexion persistante.
- DRF : JSON uniquement (interface navigable en développement), **permission par défaut `IsAuthenticated`**, pagination (`page_size` ≤ 50), filtres (django-filter + tri), limitation de débit (60/min anonyme, 240/min authentifié).
- **Erreurs centralisées** (`apps/core/exceptions.py`) : format unique `{code, message, fields}` ; erreurs inattendues journalisées côté serveur, réponse générique sans détail ; 404/500 JSON pour toute URL `/api/` inconnue.
- **App `core`** : endpoints de santé, réponses d'erreur, pagination, modèles abstraits (`TimeStampedModel`, `UUIDPrimaryKeyModel`), migration des extensions `pg_trgm`, `unaccent` et `postgis` (si disponible).
- **App `accounts` (squelette)** : modèle `User` personnalisé (téléphone E.164 comme identifiant, e-mail facultatif et unique sans casse, clé UUID, hachage Argon2). Créé dès maintenant car il doit précéder la première migration (DT-03). Aucune inscription, OTP ni JWT : phase 2.
- Administration Django (comptes techniques), préfixe configurable `DJANGO_ADMIN_URL`.
- Documentation OpenAPI (drf-spectacular), activable par `API_DOCS_ENABLED`.

### Frontend (`frontend/`)
- Client Axios unique (`src/services/api.ts`) : URL de base `VITE_API_BASE_URL`, délai 10 s, conversion de toute erreur en `ApiError` (`network`, `timeout`, `http`, `unknown`) avec message compréhensible.
- TanStack Query (pas de nouvel essai sur les erreurs 4xx), hooks `useBackendHealth`, `useDatabaseHealth`, `useZodForm` (React Hook Form + Zod), `useOnlineStatus`.
- Identité centralisée : palette dans `src/index.css` (`@theme` Tailwind), nom et coordonnées dans `src/config/brand.ts` (lus depuis `.env`).
- **Page d'accueil** : barre de navigation, hero (titre et sous-titre demandés), formulaire de recherche **explicitement indiqué comme non disponible** (bouton désactivé + message), bouton « Découvrir les métiers » (défilement vers les catégories), 8 catégories **marquées « Données de démonstration »**, trois avantages, appel aux professionnels, pied de page (présentation, contact, conditions, confidentialité, réseaux sociaux configurables).
- **Navigation mobile** à 5 entrées (Accueil, Explorer, Formation, Emploi, Profil).
- **Page « État du système »** (`/statut`) : frontend, backend et base, à partir des endpoints réels ; états *Vérification…*, *Opérationnel*, *En erreur*, *Indisponible* (icône + texte) ; actualisation automatique (30 s) et manuelle.
- **Page « Diagnostic de l'API »** (`/diagnostic-api`) : envoie les requêtes au clic, affiche code HTTP, durée et corps JSON réels.
- **Page 404** et pages « Bientôt disponible » pour les modules non livrés (explorer, formations, emplois, connexion, inscription, profil, conditions, confidentialité) : aucun lien mort.
- Pages techniques chargées à la demande ; JS initial **174 Ko gzip** (budget : 200 Ko).

### Infrastructure
- `docker-compose.yml` : `db` (postgis/postgis:17-3.5), `backend` (migrations automatiques puis serveur), `frontend` (Vite). Healthchecks, `depends_on: service_healthy`, `restart: unless-stopped`, deux réseaux (`backend`, `frontend` — le frontend n'accède pas à la base), ports publiés uniquement sur `127.0.0.1`.
- Dockerfiles multi-étapes : cible `development` et cible `production` (gunicorn ; Nginx pour le frontend avec en-têtes de sécurité et routage SPA).
- `.env.example` complet, `.gitignore`, `.gitattributes` (fins de ligne LF).
- Dépôt git dédié initialisé dans le dossier du projet (D-01). **Aucun commit effectué.**

## 3. Fichiers

### Créés
```
.env.example  .gitattributes  .gitignore  README.md  docker-compose.yml
backend/  Dockerfile  .dockerignore  manage.py  pyproject.toml
          requirements/{base,development,production}.txt
          config/{__init__,urls,wsgi,asgi}.py  config/settings/{__init__,base,development,production,test}.py
          apps/__init__.py
          apps/core/{__init__,apps,models,responses,exceptions,pagination,services,views,urls}.py
          apps/core/migrations/0001_postgresql_extensions.py
          apps/core/tests/{test_health,test_database,test_docs,test_errors,test_settings}.py
          apps/accounts/{__init__,apps,models,managers,validators,forms,admin}.py
          apps/accounts/migrations/0001_initial.py  apps/accounts/tests/test_user_model.py
frontend/ Dockerfile  .dockerignore  nginx/spa.conf
          src/config/{brand,env}.ts  src/vite-env.d.ts
          src/services/{api,health,queryClient}.ts  src/types/health.ts
          src/hooks/{useSystemStatus,useZodForm,useOnlineStatus}.ts  src/utils/cn.ts
          src/components/ui/{Button,Badge,Card,Container}.tsx
          src/components/common/{Logo,SiteHeader,SiteFooter,MobileBottomNav,ScrollManager,ServiceStatus}.tsx
          src/layouts/MainLayout.tsx  src/routes/{paths.ts,routes.tsx}
          src/modules/home/{HeroSection,CategoriesSection,BenefitsSection,JoinSection}.tsx
          src/modules/home/{demoCategories,searchSchema}.ts
          src/pages/{HomePage,NotFoundPage,ComingSoonPage,SystemStatusPage,ApiDiagnosticPage}.tsx
          src/test/{setup.ts,renderApp.tsx,fakeApi.ts}  + 5 fichiers *.test.ts(x)
docs/     cahier-des-charges.md  installation.md  phase-1.md
```

### Générés par l'outil de création Vite puis modifiés
`frontend/package.json` (dépendances, scripts `test`, `typecheck`), `vite.config.ts`, `index.html`, `src/App.tsx`, `src/main.tsx`, `src/index.css`, `public/favicon.svg`.
Fichiers de démonstration Vite supprimés : `src/App.css`, `src/assets/*`, `public/icons.svg`, `frontend/README.md`.

### Modifiés
`docs/decisions-techniques.md` (DT-32 à DT-41, journal), `docs/roadmap.md` (statut et écarts de phase 1).
Le fichier `Cahier_des_charges_Plateforme_Metiers_Togo.docx` n'a pas été modifié.

## 4. Commandes

```powershell
Copy-Item .env.example .env          # puis renseigner DJANGO_SECRET_KEY et POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps
docker compose exec backend python manage.py createsuperuser
```

Migrations à exécuter (automatiques au démarrage du conteneur backend) :
`contenttypes`, `auth`, `accounts.0001_initial`, `admin`, `core.0001_postgresql_extensions`, `sessions`.

## 5. Tests exécutés et résultats réels

### Backend — `docker compose exec backend pytest` : **29 passed**
| Fichier | Couverture |
|---|---|
| `test_health.py` (5) | `/health/` 200 sans donnée sensible ; URL versionnées ; `/health/db/` interroge réellement PostgreSQL ; 503 sans fuite d'information si la base est injoignable ; 405 au format JSON |
| `test_database.py` (4) | moteur PostgreSQL ; requête réelle ; encodage UTF8 ; `pg_trgm`/`unaccent` installées ; PostGIS installée et fonctionnelle (`ST_MakePoint`) |
| `test_docs.py` (2) | schéma OpenAPI 3 contenant les endpoints ; page Swagger |
| `test_errors.py` (7) | 404 JSON ; erreurs de validation (avec et sans champ) ; 401/403 ; Http404 ; 429 + `Retry-After` ; 500 sans détail |
| `test_settings.py` (5) | fr / Africa/Lome ; permission par défaut sécurisée ; modèle User ; `check --deploy` de production réussi ; refus de `DEBUG=True` en production |
| `test_user_model.py` (6) | normalisation +228 ; mot de passe haché ; numéro invalide refusé ; unicité du numéro ; e-mail facultatif et unique sans casse ; superutilisateur |

Également : `ruff check` (0 erreur), `ruff format --check` (35 fichiers conformes), `makemigrations --check` (aucune migration manquante), même suite exécutée **hors Docker** dans un environnement virtuel Windows : **29 passed**.

Une première exécution avait échoué sur `test_production_settings_pass_deploy_checks` : la clé de test (`"k3Y-"` répétée) n'avait que 4 caractères distincts et Django l'a jugée faible. Le test génère désormais une clé aléatoire, et `production.py` applique le même critère.

### Frontend — `npm test` : **25 passed** (5 fichiers)
| Fichier | Couverture |
|---|---|
| `api.test.ts` (8) | erreurs réseau, délai, format d'erreur du backend, corps inattendu, erreur non HTTP ; URL de base ; intercepteur |
| `HomePage.test.tsx` (5) | titre et sous-titre ; recherche signalée comme indisponible ; 8 catégories marquées « démonstration » ; avantages et appel à l'action ; aucune coordonnée inventée |
| `navigation.test.tsx` (5) | navigation principale ; 5 entrées mobiles ; lien pied de page → état du système ; **aucun lien interne vers une 404** ; page 404 |
| `SystemStatusPage.test.tsx` (5) | état de chargement ; états réels ; **jamais « Opérationnel » si le backend est injoignable** ; base en erreur (503) ; bouton Actualiser |
| `ApiDiagnosticPage.test.tsx` (2) | aucune requête avant le clic puis réponses réelles ; délai dépassé et réseau indisponible |

Également : `tsc -b` (0 erreur), `oxlint` (0 avertissement après corrections), `npm run build` réussi.

### Infrastructure (vérifications manuelles réelles)
| Vérification | Résultat |
|---|---|
| Construction des images (dev) | Réussie (après relance d'un téléchargement interrompu par le réseau) |
| Construction des cibles de production backend et frontend | Réussie ; Nginx sert `/` et `/statut` (200) avec `X-Frame-Options`, `nosniff`, `Cache-Control` |
| Démarrage des conteneurs | 3/3 `healthy` |
| Backend → PostgreSQL | `/api/v1/health/db/` : `reachable`, PostGIS, pg_trgm, unaccent installées |
| Frontend → backend (navigateur réel, Edge headless) | Page `/statut` : trois cartes « Opérationnel », valeurs réelles |
| Backend arrêté (navigateur réel) | Page `/statut` : « Indisponible » pour le backend et la base, aucun faux statut |
| CORS | `Access-Control-Allow-Origin` renvoyé pour `http://localhost:5173`, absent pour une origine non autorisée |
| Persistance | Ligne de test créée → `docker compose down` → `up --build --force-recreate` → ligne toujours présente (puis supprimée) |
| Redémarrage de Docker Desktop | Les 3 conteneurs repartent seuls et redeviennent `healthy` |
| Sauvegarde / restauration | `pg_dump` + `docker compose cp` + `pg_restore` testés sous PowerShell |
| Responsive | Captures 1366 px et 390 px vérifiées ; un badge trop large en mobile a été corrigé |

## 6. Limitations connues

- **Ports** : 5440 (base), 8010 (API) et 5173 (frontend), car 5432, 5433 et 8000 sont occupés sur ce poste. Ils sont configurables dans `.env`.
- **Pas de Redis, Celery, MinIO ni GeoDjango** : aucun usage en phase 1 ; ajout prévu en phase 3 (DT-34, DT-35).
- **`/platform/config/`** n'existe pas encore : l'identité est lue depuis `.env` côté frontend. Elle sera administrable en phase 2.
- **Pas d'authentification** : seule l'authentification par session (administration Django) est active ; le JWT arrive en phase 2.
- **Pas de `docker-compose.prod.yml`** ni de reverse proxy HTTPS : les cibles de production des images existent, le déploiement relève de la phase 9.
- **PWA** (service worker, hors ligne) non encore configurée.
- Le serveur de développement Vite et `runserver` ne doivent pas être utilisés en production.
- Les catégories de l'accueil sont des **données de démonstration** jusqu'à la phase 3.
- Aucun commit git n'a été fait : le dépôt est initialisé, mais le premier commit vous revient.

## 7. Prochaines étapes (phase 2)

Inscription par téléphone, OTP (backend SMS de test identifié), JWT (access en mémoire, refresh en cookie httpOnly), rôles multiples, permissions DRF, préférences, journal d'audit, `PlatformSetting` et `/platform/config/`, pages Connexion / Inscription / Profil.
Décision nécessaire avant la mise en production de l'OTP : **D-04, prestataire SMS**.
