# Phase 7 — Super administration, vérification et modération

Cette phase ajoute le **Super Dashboard** (`/admin-dashboard`, React), distinct de Django Admin, qui reste réservé aux
opérations techniques. Tout passe par l'API `/api/v1/admin/…` : le serveur contrôle les droits à chaque appel, le
frontend ne fait que masquer ce qui est refusé.

## 1. Diagnostic de départ

| Constat (fin de phase 6) | Conséquence |
| --- | --- |
| Un seul rôle `ADMIN` + `is_superuser` Django ; `IsPlatformAdmin` existait. | Pas de second système de rôles : « Super Administrateur » = `is_superuser`. |
| `AuditLog` existait (ajout seul) mais sans IP ni lecture API. | Ajout du champ `ip_address`, lecture seule via l'API. |
| Signalements éclatés (profils, utilisateurs, avis, formations). | Vue unifiée + modèle `ContentReport` pour les contenus non couverts. |
| Aucune vérification d'identité ou d'activité, seulement le statut d'organisation. | Module `VerificationRequest` (4 types) avec documents privés. |
| Approbations des formations/offres pilotées par variables d'environnement. | Réglage administrable (`PlatformSetting`), l'environnement reste la valeur par défaut. |

## 2. Architecture

```
backend/apps/administration/
  api.py / api_urls.py   vues DRF (admin/, public-settings/, verifications/, reports/)
  permissions.py         IsSuperAdmin, client_ip
  statistics.py          tableau de bord : tout est calculé en base, rien n'est mis en cache
  verification.py        dossiers, transitions, effets (organisation, qualification), badges
  moderation.py          registre de cibles (formation, offre, demande, profil, avis) et actions
  reports.py             dépôt, vue unifiée, traitement
  platform.py            lecture des réglages (approbations)
  middleware.py          mode maintenance
frontend/src/modules/admin/   AdminLayout, AdminKit, pages/*, MyVerificationsPage, api.ts
```

Principes : logique dans les services, erreurs `{code, message, fields}`, objet non possédé → 404, aucune suppression
physique (archivage), chaque action sensible écrite au journal d'audit.

## 3. Pages du Super Dashboard

`/admin-dashboard` (tableau de bord), `/users`, `/users/:id`, `/roles`, `/verifications`, `/organizations`,
`/moderation`, `/reports`, `/categories`, `/trainings`, `/jobs`, `/missions`, `/audit-logs`, `/settings`.
Côté utilisateur : `/mes-verifications`. Un bandeau public (message d'information ou de maintenance) s'affiche dans le
gabarit principal.

## 4. Endpoints

Tous sous `/api/v1/`. Accès : `ADMIN` ou super-utilisateur, sauf mention.

| Méthode et chemin | Rôle |
| --- | --- |
| `GET admin/dashboard/?period=day\|week\|month\|year&start&end` | Statistiques réelles et séries |
| `GET admin/users/`, `GET/PATCH admin/users/{id}/` | Liste filtrée ; modification limitée (noms) |
| `POST admin/users/{id}/suspend/`, `…/reactivate/` | Suspension (motif obligatoire, sessions révoquées) |
| `POST admin/users/{id}/roles/`, `…/roles/revoke/` | Attribution et retrait de rôle |
| `GET admin/roles/`, `GET admin/roles/{code}/users/` | Catalogue et membres |
| `GET admin/verifications/`, `GET …/{id}/`, `POST …/{id}/{start_review,request_info,validate,reject,suspend}/` | Dossiers |
| `GET admin/verifications/{id}/documents/{doc}/` | Document privé (consultation journalisée) |
| `GET admin/organizations/`, `POST admin/organizations/{id}/verification/` | Statut des organisations |
| `GET admin/moderation/`, `POST admin/moderation/{type}/{id}/{approve,refuse,hide,restore}/`, `GET …/history/` | File et actions |
| `GET admin/reports/`, `POST admin/reports/{source}/{id}/handle/` | Signalements unifiés |
| `GET admin/audit-logs/` | Journal (lecture seule) |
| `GET/POST admin/categories/{model}/`, `PATCH …/{id}/` | Référentiels, archivage via `is_active` |
| `GET/PUT admin/settings/` | Paramètres (PUT : super-administrateur + mot de passe) |
| `GET admin/trainings/`, `jobs/`, `missions/` et `POST …/{id}/{suspend,restore}/` | Contenus |
| `GET admin/exports/{registrations,opportunities,trainings,users,audit}/` | CSV (`users`, `audit` : super-administrateur) |
| `GET public-settings/` (public) | Nom, contact, bandeau, maintenance — jamais de secret |
| `GET/POST verifications/`, `GET …/{id}/`, `POST …/{id}/documents/`, `GET …/{id}/documents/{doc}/`, `POST …/{id}/respond/` | Espace du demandeur |
| `POST reports/` | Signaler un contenu (offre, demande, organisation, réalisation) |

## 5. Permissions et garde-fous

- Utilisateur ordinaire, professionnel, modérateur : **403** sur tout `admin/…` ; anonyme : 401.
- Rôle `ADMIN` : attribuable uniquement par un super-administrateur, **avec confirmation par mot de passe**
  (authentification renforcée) ; jamais à soi-même (`self_assignment`) ; le retrait du dernier administrateur actif est
  refusé (`last_admin`).
- Suspension : motif obligatoire, pas de suspension de soi-même, un administrateur simple ne suspend pas un
  super-administrateur, **le dernier super-administrateur actif est protégé** (`last_superuser`).
- Paramètres : super-administrateur + mot de passe. Aucun secret ni variable d'environnement n'est stocké ni exposé.
- Modification d'un compte : noms seulement — jamais téléphone, e-mail, mot de passe, droits.
- Mode maintenance : écritures `/api/` suspendues (503 `maintenance`) sauf `/auth/` et `/admin/`.
- Journal : ajout seul, aucune route de modification ou suppression ; adresse IP enregistrée **uniquement** si
  `AUDIT_STORE_IP=True` (défaut : non).
- Exports : agrégats ; l'export des comptes est anonymisé (identifiant tronqué, sans nom ni téléphone).
- Documents de vérification : stockage privé, nom aléatoire, accès au demandeur et aux administrateurs, `Cache-Control:
  private, no-store`, jamais dans les profils publics (seuls des badges validés y figurent).
- Signalements : un auteur n'accède jamais à ceux d'autrui ; un seul signalement ouvert par auteur et contenu
  (contrainte en base) ; 3 signalements ouverts distincts → priorité `URGENT`.

## 6. Modèles ajoutés ou modifiés

Nouveaux : `PlatformSetting` (singleton), `VerificationRequest` (contrainte : un seul dossier actif par cible),
`VerificationDocument`, `VerificationEvent`, `ContentReport`. Modifiés : `AuditLog.ip_address`,
`Training.suspended_by_admin`, `Opportunity` (suspension administrative), types de notification (`VERIFICATION`).
Migrations : `administration/0002`, `training/0002`, `notifications/0004`.

## 7. Résultats réels des tests

- Backend : **77 tests** dédiés (`apps/administration/tests`) : accès (anonyme, ordinaire, professionnel, modérateur),
  comptes, rôles (mot de passe, auto-attribution, dernier administrateur), vérification (flux complet, documents privés,
  effet sur l'organisation), modération, signalements (confidentialité, contrainte), audit (IP), statistiques réelles,
  exports, paramètres, maintenance, référentiels. Suite complète : **460 tests backend passent** (383 avant la phase) ; frontend : **150 tests** (141 avant).
- Les tests ont révélé et fait corriger trois défauts réels : `select_for_update` sur jointure externe (validation d'un
  dossier), `iterator()` après `prefetch_related` (export des comptes), absence de parseur multipart sur l'envoi de
  justificatifs.
- Frontend : **9 tests** (`admin.test.tsx`) : refus d'accès, navigation, statistiques, filtres transmis au serveur, erreurs,
  paramètres, page « Mes vérifications ».
- Vérification en direct : API réelle (comptes temporaires, supprimés ensuite) et parcours Edge à 390 px et 1280 px : les
  12 pages se chargent, aucun débordement horizontal, un membre ordinaire n'accède pas au tableau de bord.

## 8. Limites assumées

- Pas de double authentification (2FA) : seule la confirmation par mot de passe est en place.
- La demande de vérification d'une organisation ou d'une qualification n'a pas encore de bouton dédié dans
  « Mon organisation » / profil ; l'API est prête, `/mes-verifications` couvre identité et activité.
- Les graphiques sont des histogrammes simples sans bibliothèque externe, avec alternative textuelle.
- Pas de bouton « Signaler » sur toutes les pages publiques : l'API `POST /reports/` est disponible.

## 9. Commandes PowerShell

```powershell
docker compose up -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser   # Super Administrateur
docker compose exec backend python -m pytest apps/administration -q
docker compose exec backend ruff check .
cd frontend; npx tsc -b; npx oxlint src; npx vitest run src/modules/admin
```

Optionnel : `AUDIT_STORE_IP=True` dans `.env` pour consigner l'IP des administrateurs (à n'activer que si la base
légale le justifie).
