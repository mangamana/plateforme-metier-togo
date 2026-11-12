# Artimets

> *Connecter • Valoriser • Faire Grandir les Talents.* Nom modifiable sans toucher au code (variables `PLATFORM_NAME` et `VITE_PLATFORM_NAME`) ; logo dans `frontend/public/`.

Plateforme numérique nationale des métiers, compétences et opportunités professionnelles du Togo :
**Apprendre • Travailler • Entreprendre • Transmettre.**

Elle permettra de trouver un professionnel, de valoriser ses compétences et son portfolio, de se former,
de trouver un emploi ou une mission, et de transmettre son savoir-faire.

**État actuel : phase 6 (emploi, recrutement et missions temporaires) terminée, en attente de validation.** La recherche de
professionnels arrive dans les phases suivantes ; voir [docs/roadmap.md](docs/roadmap.md).

### Fonctionnalités disponibles

| Phase | Fonctionnalités |
|---|---|
| 1 | Page d'accueil, état du système, diagnostic de l'API, API de santé, documentation OpenAPI |
| 2 | Inscription par téléphone, vérification par code SMS (simulé en développement), connexion / déconnexion, session sécurisée (JWT + cookie httpOnly), mot de passe oublié, changement de mot de passe, déconnexion de tous les appareils, gestion du compte, rôles multiples (activation libre ou soumise à validation), examen des demandes par les administrateurs, journal de sécurité |

| 6 | Offres d'emploi, stages, apprentissages et missions temporaires (catalogues filtrables, besoin urgent affiché sans favoritisme), candidatures avec CV privé, suivi par statut, entretiens (proposition, acceptation, modification), messagerie réutilisée, disponibilité des professionnels (immédiate, à partir d'une date, temps partiel, missions), recherche de professionnels disponibles pour les recruteurs, pages candidat et recruteur |
| 5 | Catalogue public des formations (recherche et filtres), publication par les formateurs et les centres, candidatures avec places limitées et liste d'attente, modules et progression réelle, présences, compétences acquises, attestations PDF vérifiables en ligne (document de suivi, non officiel), invitations de formateurs dans un centre, statistiques |
| 4 | Demandes de services (brouillon, publication, annulation, expiration), propositions avec comparaison, acceptation d'une seule proposition, messagerie privée avec pièces jointes et blocage, notifications avec préférences, avis vérifiés et réputation sur le profil public, administration et modération (aucun paiement en ligne) |
| 3 | Profil professionnel en 8 étapes (brouillon puis publication), complétion transparente, page publique `/professionnels/{slug}`, référentiel administrable (18 catégories, 56 métiers, spécialités, compétences sans doublon, langues), suggestion de métier manquant, expériences, qualifications avec justificatif privé, portfolio (photos allégées et nettoyées, vidéo MP4), localités hiérarchiques et zones d'intervention, disponibilité, tarifs indicatifs en FCFA, profil formateur, profil d'organisation, signalement de profil, journal d'audit |

Documentation détaillée : [authentification](docs/authentication.md), [rôles et permissions](docs/roles-and-permissions.md),
[sécurité](docs/security.md), [profils](docs/profiles.md), [métiers et compétences](docs/professions-and-skills.md),
[portfolio](docs/portfolio.md), [localités](docs/locations.md), [médias](docs/media-storage.md),
rapports de phase [2](docs/phase-2.md), [3](docs/phase-3.md), [4](docs/phase-4.md), [5](docs/phase-5.md), [6](docs/phase-6.md), [7](docs/phase-7.md), [8](docs/phase-8.md) et [9](docs/phase-9.md).

---

## 1. Technologies

| Couche | Technologies |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework 3.18, simplejwt, drf-spectacular, django-filter, django-cors-headers, django-environ, psycopg 3, phonenumbers, Pillow |
| Base de données | PostgreSQL 17 + PostGIS 3.5 (image Docker `postgis/postgis:17-3.5`) |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router 7, TanStack Query 5, Axios, React Hook Form, Zod, Lucide |
| Tests | pytest + pytest-django ; Vitest + Testing Library |
| Qualité | ruff (Python), oxlint (TypeScript) |
| Infrastructure | Docker, Docker Compose ; Nginx pour servir le frontend en production |

## 2. Prérequis

| Outil | Version | Usage |
|---|---|---|
| Docker Desktop | 4.x (moteur 29+) avec Docker Compose v2 | **Méthode recommandée** |
| Git | récent | Gestion du code |
| Python | 3.12 | Optionnel : backend hors Docker |
| Node.js | 24 (npm 11) | Optionnel : frontend hors Docker |

PostGIS n'étant pas installé sur la plupart des postes Windows, **la base de données tourne toujours dans Docker**.

## 3. Installation

```powershell
git clone <url-du-depot> PLATEFORME-METIERS-TOGO
cd PLATEFORME-METIERS-TOGO
Copy-Item .env.example .env
```

Linux / macOS : `cp .env.example .env`

## 4. Configuration du fichier `.env`

Le fichier `.env` (à la racine) est **unique** pour le backend, le frontend et Docker Compose. Il n'est jamais
commité (voir `.gitignore`). Remplacer au minimum :

| Variable | À faire |
|---|---|
| `DJANGO_SECRET_KEY` | Générer : `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `POSTGRES_PASSWORD` | Choisir un mot de passe fort (avant le **premier** démarrage de la base) |

Autres variables utiles :

| Variable | Défaut | Rôle |
|---|---|---|
| `POSTGRES_HOST_PORT` | `5440` | Port de PostgreSQL sur la machine (évite le 5432 d'un PostgreSQL local) |
| `BACKEND_HOST_PORT` | `8010` | Port de l'API sur la machine |
| `FRONTEND_HOST_PORT` | `5173` | Port du frontend |
| `VITE_API_BASE_URL` | `http://localhost:8010/api/v1` | URL de l'API appelée par le navigateur |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,...` | Origines autorisées à appeler l'API |
| `API_DOCS_ENABLED` | `True` | Active `/api/v1/docs/` et `/api/v1/schema/` |
| `VITE_CONTACT_*`, `VITE_SOCIAL_*` | vides | Coordonnées et réseaux affichés dans le pied de page (rien n'est affiché si vide) |
| `JWT_ACCESS_TOKEN_LIFETIME_MINUTES` / `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | `10` / `14` | Durée des jetons |
| `JWT_SIGNING_KEY` | vide (= clé Django) | Clé de signature des jetons, séparable de la clé Django |
| `AUTH_COOKIE_SECURE` | `False` en dev | **`True` obligatoire en production** (HTTPS) |
| `SMS_BACKEND` | `apps.core.sms.SimulatedSmsBackend` | Fournisseur SMS. Le simulé n'envoie **aucun** SMS et est interdit en production |
| `OTP_DEV_EXPOSE_CODE` | `True` en dev | Affiche le code de test dans l'interface (simulé uniquement ; interdit en production) |
| `OTP_TTL_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_COOLDOWN_SECONDS`, `OTP_MAX_SENDS_PER_HOUR` | 300, 5, 60, 5 | Règles des codes de vérification |
| `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` | 5 / 15 | Verrouillage d'un numéro après des échecs de connexion |
| `THROTTLE_*_RATE` | voir `.env.example` | Limites par adresse IP des endpoints sensibles |

> Mise à jour depuis la phase 1 : ajoutez à votre `.env` le bloc « Authentification » et « SMS » de `.env.example`.

Si vous changez `BACKEND_HOST_PORT`, mettez à jour `VITE_API_BASE_URL` ; si vous changez `FRONTEND_HOST_PORT`,
mettez à jour `CORS_ALLOWED_ORIGINS` et `CSRF_TRUSTED_ORIGINS`.

## 5. Démarrage avec Docker (recommandé)

```powershell
docker compose up -d --build     # construit et démarre db, backend, frontend
docker compose ps                # les trois services doivent être "healthy"
```

Les migrations sont appliquées automatiquement au démarrage du backend.

| Service | Adresse |
|---|---|
| Application | http://localhost:5173 |
| État du système | http://localhost:5173/statut |
| Diagnostic API | http://localhost:5173/diagnostic-api |
| API — santé | http://localhost:8010/api/v1/health/ |
| API — santé base | http://localhost:8010/api/v1/health/db/ |
| Documentation API (Swagger) | http://localhost:8010/api/v1/docs/ |
| Schéma OpenAPI | http://localhost:8010/api/v1/schema/ |
| Administration Django | http://localhost:8010/admin/ |
| Espace professionnel | http://localhost:5173/espace-professionnel (rôle Professionnel) |
| Éditeur du profil | http://localhost:5173/espace-professionnel/profil |
| Portfolio | http://localhost:5173/espace-professionnel/portfolio |
| Compétences | http://localhost:5173/espace-professionnel/competences |
| Profil public | http://localhost:5173/professionnels/{slug} (après publication) |
| Profil formateur | http://localhost:5173/espace-formateur/profil (rôle Formateur) |
| Mon organisation | http://localhost:5173/mon-organisation |

### Données initiales (phase 3)

Chargées **automatiquement par les migrations** (idempotentes) : les 18 catégories, 56 métiers, spécialités,
compétences et 7 langues (base modifiable dans l'administration), le Togo et ses 5 régions (ISO 3166-2:TG).
Les préfectures, communes et quartiers ne sont **pas inventés** : ils s'importent depuis une source officielle
(voir [docs/locations.md](docs/locations.md)) :

```powershell
docker compose cp .\prefectures.csv backend:/tmp/prefectures.csv
docker compose exec backend python manage.py import_locations /tmp/prefectures.csv --source "Source officielle, année" --dry-run
docker compose exec backend python manage.py import_locations /tmp/prefectures.csv --source "Source officielle, année"
```

Les photos et vidéos téléversées sont stockées dans `backend/media/` (public) et les justificatifs dans
`backend/private_media/` (privé, jamais servi par URL) ; voir [docs/media-storage.md](docs/media-storage.md).

Commandes courantes :

```powershell
docker compose logs -f backend   # journaux du backend
docker compose stop              # arrêter sans supprimer
docker compose down              # arrêter et supprimer les conteneurs — les DONNÉES SONT CONSERVÉES
docker compose up -d --build     # reconstruire après modification des dépendances
```

> ⚠️ `docker compose down -v` **supprime le volume de la base de données** et toutes ses données.

### Rôles et compte administrateur

Les 9 rôles sont créés automatiquement par les migrations. Pour les recréer ou resynchroniser leurs libellés :

```powershell
docker compose exec backend python manage.py seed_roles          # idempotent
docker compose exec backend python manage.py seed_roles --sync
```

Aucun administrateur n'est créé automatiquement :

```powershell
docker compose exec backend python manage.py createsuperuser                 # numéro au format +228XXXXXXXX
docker compose exec backend python manage.py assign_role +228XXXXXXXX ADMIN  # facultatif : rôle métier ADMIN
docker compose exec backend python manage.py assign_role +228XXXXXXXX MODERATOR --revoke
```

Un super-utilisateur peut ensuite examiner les demandes de rôle sur http://localhost:5173/mon-espace/administration/demandes-de-role.

### Vérification du téléphone en développement

Aucun fournisseur SMS réel n'est configuré (décision D-04). Avec `SMS_BACKEND=apps.core.sms.SimulatedSmsBackend` :

- **aucun SMS n'est envoyé** ; l'interface l'indique (« Mode développement — aucun SMS n'a été envoyé ») ;
- si `OTP_DEV_EXPOSE_CODE=True`, le code de test s'affiche dans cet encadré et dans la réponse API (`dev_code`) ;
- le code n'est jamais écrit dans les journaux ; en base, seule son empreinte est stockée.

En production, le démarrage est refusé avec le fournisseur simulé ou `OTP_DEV_EXPOSE_CODE=True`.

## 6. Démarrage du backend hors Docker (optionnel)

La base reste dans Docker (`docker compose up -d db`) ; le backend utilise `POSTGRES_HOST=localhost` et
`POSTGRES_PORT=5440` du fichier `.env`.

**Windows PowerShell**

```powershell
docker compose up -d db
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements\development.txt
python manage.py migrate
python manage.py runserver 8010
```

**Linux / macOS**

```bash
docker compose up -d db
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements/development.txt
python manage.py migrate
python manage.py runserver 8010
```

## 7. Démarrage du frontend hors Docker (optionnel)

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173
```

Le frontend lit le fichier `.env` de la racine (`VITE_API_BASE_URL`).
Si le conteneur `frontend` tourne déjà, arrêtez-le (`docker compose stop frontend`) pour libérer le port 5173.

## 8. Migrations

```powershell
docker compose exec backend python manage.py makemigrations     # après modification d'un modèle
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py showmigrations
```

## 9. Tests

```powershell
# Backend (dans Docker, base PostGIS de test créée automatiquement)
docker compose exec backend pytest
docker compose exec backend ruff check .

# Frontend
cd frontend
npm test              # Vitest (≈ 2 min : 2 processus, pour rester stable avec Docker en parallèle)
npm run typecheck     # TypeScript
npm run lint          # oxlint
npm run build         # build de production
```

Tâches planifiées (expiration des demandes et propositions, rappels) :

```powershell
docker compose exec backend python manage.py run_scheduled_tasks
```

À programmer régulièrement (planificateur Windows ou cron) : sans cela, rien n'expire automatiquement.

Hors Docker : `cd backend; .\.venv\Scripts\python.exe -m pytest` (la base Docker doit être démarrée).

> ⚠️ Ne lancez pas la suite backend **simultanément** dans Docker et hors Docker : les deux utilisent la même base
> de test PostgreSQL et se perturbent (erreurs massives). Lancées l'une après l'autre, elles réussissent.

## 10. Structure du projet

```
PLATEFORME-METIERS-TOGO/
├── backend/            Django : config/ (settings par environnement), apps/{core, accounts, administration,
│                       locations, professions, profiles, portfolios, organizations,
│                       services, quotes, messaging, notifications, reviews, training, jobs}
├── frontend/           React + Vite : src/{components,layouts,pages,modules,services,hooks,routes,...}
├── docs/               Cahier des charges, architecture, base de données, API, feuille de route, phases
├── docker-compose.yml  Environnement de développement
└── .env.example        Modèle de configuration
```

Documentation détaillée : [docs/installation.md](docs/installation.md), [docs/phase-1.md](docs/phase-1.md),
[docs/architecture.md](docs/architecture.md).

## 11. Dépannage

| Problème | Cause probable | Solution |
|---|---|---|
| `port is already allocated` | Un autre programme utilise 5440, 8010 ou 5173 | Changer `POSTGRES_HOST_PORT`, `BACKEND_HOST_PORT` ou `FRONTEND_HOST_PORT` dans `.env` (et les URL associées) |
| `failed to connect to the docker API` | Docker Desktop n'est pas lancé | Démarrer Docker Desktop puis relancer la commande |
| « Activez d'abord le rôle Professionnel » | Rôle non activé | `/mon-espace` → « Activer un autre rôle » → Professionnel |
| Publication refusée | Conditions minimales non remplies (téléphone vérifié, intitulé, description courte, métier, région) | La liste des éléments manquants s'affiche à l'étape 8 |
| « Format non autorisé » / « ne correspond pas à son format » | Extension non acceptée ou fichier renommé | Images JPG, PNG, WebP ; vidéo MP4 ; justificatif PDF, JPG, PNG |
| Aucune préfecture proposée | Découpage officiel pas encore importé | Saisir le quartier ou village en texte libre ; importer les données (`import_locations`) |
| Photos invisibles en local | Backend arrêté ou `DJANGO_DEBUG=False` (Django ne sert `/media/` qu'en développement) | Vérifier le backend ; en production, `/media/` est servi par Nginx |
| `lookup registry-1.docker.io: no such host` / `unexpected EOF` | Coupure réseau pendant le téléchargement des images | Relancer `docker compose up -d --build` |
| `POSTGRES_DB manquant dans .env` | Fichier `.env` absent | `Copy-Item .env.example .env` |
| Backend « unhealthy », `password authentication failed` | `POSTGRES_PASSWORD` modifié après la création de la base | Remettre l'ancien mot de passe, ou (perte de données) recréer le volume avec `docker compose down -v` |
| La page État du système affiche « Indisponible » | Backend arrêté ou `VITE_API_BASE_URL` incorrect | `docker compose ps`, vérifier l'URL, redémarrer le frontend après modification de `.env` |
| Erreur CORS dans la console du navigateur | Origine du frontend absente de `CORS_ALLOWED_ORIGINS` | Ajouter l'origine exacte (schéma + hôte + port) puis `docker compose restart backend` |
| Modifications du frontend non prises en compte (Docker sous Windows) | Surveillance des fichiers | Vérifier `VITE_USE_POLLING=true` dans `.env` |
| Nouvelle dépendance npm absente dans le conteneur | Volume `node_modules` ancien | `docker compose stop frontend; docker volume rm metiers-togo_frontend_node_modules; docker compose up -d --build frontend` (ne touche pas à la base) |
| `.\.venv\Scripts\Activate.ps1` refusé | Politique d'exécution PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Connexion refusée avec `account_locked` | 5 échecs en 15 min sur ce numéro | Attendre la fin du délai (`Retry-After`) ou ajuster `LOGIN_*` en développement |
| « Veuillez patienter avant de demander un nouveau code » | Délai de 60 s entre deux codes | Attendre le compte à rebours affiché |
| `sms_unavailable` (503) | `SMS_BACKEND` sur `DisabledSmsBackend` (aucun fournisseur) | En développement : `SMS_BACKEND=apps.core.sms.SimulatedSmsBackend` puis `docker compose restart backend` |
| Session perdue après rechargement de la page | Cookie non transmis : origine absente de `CORS_ALLOWED_ORIGINS`, ou `AUTH_COOKIE_SECURE=True` sans HTTPS en local | Vérifier ces deux variables puis redémarrer le backend |
| Le backend refuse de démarrer en production | Configuration non sûre (message explicite : DEBUG, SMS simulé, cookie non sécurisé…) | Corriger la variable indiquée |
