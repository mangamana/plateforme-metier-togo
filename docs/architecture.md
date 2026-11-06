# Architecture technique

> Statut : **proposition phase 0 — en attente de validation**. Les choix marqués ⚠ dépendent d'une décision listée dans `decisions-techniques.md`.

## 1. Vue d'ensemble

Monolithe modulaire : un backend Django unique découpé en applications indépendantes, un frontend React séparé, une API REST versionnée `/api/v1/`.

```mermaid
flowchart LR
    subgraph Client
        PWA[PWA React<br/>navigateur mobile / desktop]
    end
    subgraph Edge
        NGINX[Nginx<br/>HTTPS, fichiers statiques,<br/>reverse proxy]
    end
    subgraph App
        API[Django + DRF<br/>ASGI - uvicorn]
        WS[Django Channels<br/>WebSocket - phase 4+]
        WORKER[Celery worker]
        BEAT[Celery beat]
    end
    subgraph Data
        PG[(PostgreSQL + PostGIS)]
        REDIS[(Redis<br/>broker, cache, throttling)]
        S3[(Stockage S3<br/>public / privé)]
    end
    SMS[Prestataire SMS ⚠]
    OSM[Tuiles OpenStreetMap ⚠]

    PWA -->|/api/v1/| NGINX --> API
    PWA -->|/ws/| NGINX --> WS
    PWA -->|médias publics| S3
    PWA -->|tuiles carte| OSM
    API --> PG
    API --> REDIS
    API -->|URLs présignées| S3
    WS --> REDIS
    WORKER --> PG
    WORKER --> S3
    WORKER --> SMS
    BEAT --> REDIS
    API -->|tâches| REDIS --> WORKER
```

### Principes

1. **Le serveur est la seule source d'autorité** : permissions, transitions de statut, visibilité des données.
2. **Logique métier dans `services.py`**, jamais dans les vues ni les serializers. Les vues orchestrent : authentifier → autoriser → valider → appeler le service → sérialiser.
3. **Données publiques et privées séparées** au niveau des serializers (serializers « public » distincts des serializers « owner » / « staff »).
4. **Aucune donnée inventée** : pas de coordonnées, de professionnels, de formations ou d'offres fictifs. Les données de démonstration sont marquées `is_demo=True` et refusées en production.
5. **Simplicité d'abord** : REST + polling avant WebSocket ; recherche PostgreSQL avant moteur externe ; Celery seulement pour ce qui doit être asynchrone (SMS, images, expirations).
6. **Intégrations externes derrière une interface** (SMS, stockage, paiement futur) avec un backend de test explicitement nommé, jamais actif en production.

## 2. Pile technique

| Couche | Choix | Version cible ⚠ | Justification |
|---|---|---|---|
| Langage backend | Python | 3.12 | Déjà installé ; supporté par Django 5.2 |
| Framework | Django | **5.2 LTS** | Support jusqu'en avril 2028 |
| API | Django REST Framework | 3.16.x | Standard, permissions fines |
| Auth API | djangorestframework-simplejwt | 5.x | Rotation + liste noire des refresh tokens |
| Documentation API | drf-spectacular | dernière stable | OpenAPI 3 → types TypeScript générés |
| Filtres | django-filter | dernière stable | Filtres déclaratifs |
| Géographie | GeoDjango + PostGIS | PostGIS 3.5 | `ST_DWithin`, index GiST |
| Base | PostgreSQL | 17 (image `postgis/postgis`) | `pg_trgm`, `unaccent`, plein texte français |
| Temps réel | Django Channels + channels-redis | 4.x | Phase 4+ |
| Tâches | Celery + Redis | 5.x / 7.x | SMS, images, expirations, notifications |
| Stockage | django-storages + boto3 | — | S3 compatible (MinIO en dev) |
| Images | Pillow | — | Variantes WebP, suppression EXIF |
| Téléphones | phonenumbers | — | Validation E.164, région TG |
| Config | django-environ | — | Lecture `.env` typée |
| Serveur | uvicorn (workers gunicorn) | — | ASGI requis par Channels |
| Frontend | React + TypeScript + Vite | React 19, Vite 7 | Imposé |
| Styles | Tailwind CSS | 4.x | Imposé ; thème par variables CSS |
| Routage | React Router | 7.x (mode bibliothèque) | Imposé |
| Données serveur | TanStack Query | 5.x | Cache, reprise, mode hors ligne partiel |
| Formulaires | React Hook Form + Zod | — | Imposé |
| Composants | Radix UI (primitives) + composants maison style « shadcn » | — | Accessibilité sans imposer un design |
| Icônes | lucide-react | — | Jeu cohérent, tree-shakable |
| Carte | Leaflet + react-leaflet | — | OSM, léger |
| PWA | vite-plugin-pwa (Workbox) | — | Cache hors ligne, installation |
| i18n | react-i18next (front), gettext (back) | — | fr puis ewe/mina/kabiyè |
| Tests back | pytest, pytest-django, factory-boy | — | Imposé |
| Tests front | Vitest, Testing Library, MSW | — | Imposé |
| Parcours | Playwright | — | Parcours critiques (phase 4+) |
| Infra | Docker, Docker Compose, Nginx | — | Imposé |

Les versions exactes seront figées (fichiers de verrouillage) au début de la phase 1 après vérification des versions stables disponibles.

## 3. Organisation du dépôt

```
PLATEFORME-METIERS-TOGO/
├── backend/
│   ├── config/                    # settings/{base,dev,test,prod}.py, urls, asgi, celery
│   ├── apps/
│   │   ├── core/                  # modèles abstraits, pagination, erreurs, stockage, état
│   │   ├── accounts/              # User, rôles, OTP, JWT, préférences
│   │   ├── locations/             # Régions → quartiers
│   │   ├── professions/           # Catégories, métiers, spécialités, compétences
│   │   ├── profiles/              # Profil pro, compétences utilisateur, carnet
│   │   ├── portfolios/            # Réalisations et médias
│   │   ├── organizations/         # Centres, entreprises, membres
│   │   ├── services/              # Demandes de services
│   │   ├── quotes/                # Devis
│   │   ├── messaging/             # Conversations, messages, blocages
│   │   ├── notifications/         # Notifications in-app / SMS
│   │   ├── reviews/               # Avis, réponses, signalements
│   │   ├── training/              # Formations, sessions, inscriptions, progression
│   │   ├── employment/            # Offres, missions, candidatures, entretiens
│   │   ├── verification/          # Demandes, justificatifs privés, décisions
│   │   ├── administration/        # Audit, paramètres plateforme, statistiques
│   │   └── marketplace/           # Phase 8 uniquement (créée à ce moment-là)
│   ├── requirements/{base,dev,prod}.txt
│   ├── conftest.py
│   ├── manage.py
│   └── Dockerfile
├── frontend/
│   ├── public/
│   └── src/
│       ├── app/                   # providers, router, layout racine
│       ├── config/                # brand.ts (valeurs par défaut), env.ts
│       ├── components/ui/         # boutons, champs, cartes, dialogues (Radix)
│       ├── components/layout/     # barre mobile 5 entrées, en-tête, pied
│       ├── modules/<domaine>/     # api.ts, hooks.ts, schemas.ts, components/, pages/
│       ├── lib/                   # client HTTP, auth, formatage FCFA/téléphone
│       ├── i18n/                  # fr/ (puis ee/, gej/, kbp/)
│       ├── types/api.d.ts         # généré depuis OpenAPI
│       └── main.tsx
├── infra/
│   ├── nginx/                     # conf dev/prod
│   └── backup/                    # scripts pg_dump + restauration
├── docs/
├── docker-compose.yml             # développement
├── docker-compose.prod.yml        # production
├── .env.example
└── README.md
```

### Structure type d'une application Django

```
apps/services/
├── models.py          # modèles + contraintes DB
├── serializers.py     # public / owner / staff séparés
├── views.py           # ViewSets fins
├── urls.py
├── permissions.py     # permissions objet
├── services.py        # règles métier, transitions de statut, effets de bord
├── selectors.py       # requêtes de lecture complexes (recherche, listes filtrées)
├── filters.py
├── tasks.py           # tâches Celery (si besoin)
├── admin.py
└── tests/
    ├── factories.py
    ├── test_models.py
    ├── test_services.py
    └── test_api.py    # dont tests de permissions systématiques
```

`selectors.py` est un ajout justifié : il isole les requêtes de lecture (souvent volumineuses en recherche) des écritures.

## 4. Modules backend

| App | Responsabilité | Modèles principaux | Phase |
|---|---|---|---|
| `core` | Socle technique | `TimeStampedModel`, `UUIDModel`, `StatusHistoryBase`, `DemoFlagMixin` (abstraits) | 1 |
| `accounts` | Identité, rôles, OTP, sessions | `User`, `Role`, `UserRole`, `OTPChallenge`, `UserPreference` | 2 |
| `administration` | Audit, paramètres, stats | `AuditLog`, `PlatformSetting`, `LegalDocument` | 2 (audit), 7 (reste) |
| `locations` | Référentiel géographique | `Locality` | 3 |
| `professions` | Référentiel métiers | `Category`, `Profession`, `Specialty`, `Skill` | 3 |
| `profiles` | Profil pro, compétences, carnet | `ProfessionalProfile`, `ProfileProfession`, `UserSkill`, `SkillValidation` | 3 |
| `portfolios` | Réalisations | `PortfolioItem`, `PortfolioMedia` | 3 |
| `services` | Demandes | `ServiceRequest`, `ServiceRequestPhoto`, `ServiceRequestStatusHistory` | 4 |
| `quotes` | Devis | `Quote`, `QuoteStatusHistory` | 4 |
| `messaging` | Échanges | `Conversation`, `ConversationParticipant`, `Message`, `MessageAttachment`, `UserBlock` | 4 |
| `notifications` | Alertes | `Notification`, `NotificationPreference` | 4 |
| `reviews` | Réputation, signalements | `Review`, `ReviewResponse`, `Report` | 4 |
| `organizations` | Centres, entreprises | `Organization`, `OrganizationMember`, `OrganizationInvitation` | 5 |
| `training` | Formations | `Training`, `TrainingModule`, `TrainingSession`, `Enrollment`, `ModuleProgress`, `Assessment`, `Certificate` | 5 |
| `employment` | Emploi, missions | `Opportunity`, `Application`, `Interview` | 6 |
| `verification` | Vérification | `VerificationRequest`, `VerificationDocument`, `VerificationDecision` | 7 |
| `marketplace` | Annonces matériel | `Listing`, `ListingPhoto` | 8 |

### Dépendances entre modules

```mermaid
flowchart TD
    core --> accounts
    accounts --> administration
    core --> locations
    core --> professions
    accounts --> profiles
    locations --> profiles
    professions --> profiles
    profiles --> portfolios
    profiles --> services
    services --> quotes
    accounts --> messaging
    accounts --> notifications
    quotes --> reviews
    accounts --> organizations
    organizations --> training
    profiles --> training
    organizations --> employment
    portfolios --> employment
    training --> reviews
    employment --> reviews
    organizations --> verification
    profiles --> verification
```

Règles de dépendance :
- Une app ne lit les modèles d'une autre app que via ses `selectors` / `services` publics, pas en modifiant directement ses objets.
- `notifications` et `administration.audit` sont des services transverses appelés explicitement (`notify(...)`, `audit.record(...)`), **pas via des signaux implicites** pour les actions métier : le flux reste lisible et testable.
- `messaging` ne dépend pas de `services` : une conversation porte une référence générique optionnelle à son contexte (demande, candidature, inscription).
- Aucune dépendance circulaire entre apps (vérifiée par un test d'import en CI).

## 5. Authentification et sessions

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant F as Frontend
    participant A as API
    participant S as Prestataire SMS
    U->>F: Téléphone + mot de passe
    F->>A: POST /auth/register/
    A->>A: Crée User (is_phone_verified=false), OTPChallenge (code haché)
    A-->>S: Envoi SMS (tâche Celery)
    U->>F: Code reçu
    F->>A: POST /auth/verify-otp/
    A-->>F: access (corps JSON) + refresh (cookie httpOnly)
    F->>A: Requêtes avec Authorization: Bearer access
    F->>A: POST /auth/refresh/ (cookie) → nouvel access, refresh roté
```

- **Access token** JWT court (10 min) gardé **en mémoire** côté frontend (jamais `localStorage`).
- **Refresh token** (14 jours, rotation, liste noire) dans un cookie `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth/`. L'endpoint de refresh exige en plus un en-tête personnalisé (`X-Requested-With`) contre le CSRF.
- Changement de mot de passe, suspension ou « déconnecter partout » → invalidation de tous les refresh tokens.
- **OTP** : 6 chiffres, haché (HMAC), validité 5 min, 5 essais max, 3 envois / 15 min et 10 / 24 h par numéro, plus limite par IP. Champ `purpose` : `register`, `login`, `reset_password`, `change_phone`.
- **Backends SMS** : `SmsBackend` (interface) → `ConsoleSmsBackend` (dev/test : écrit le code dans les journaux avec la mention `[TEST - SMS NON ENVOYÉ]`, refuse de démarrer si `DEBUG=False`) et un backend réel ⚠ à implémenter après choix du prestataire.
- Mots de passe : hachage **Argon2** (`argon2-cffi`), validateurs Django (longueur ≥ 8, mots courants). Prise en compte d'utilisateurs peu habitués : pas de règles de complexité excessives, mais longueur minimale.
- Connexion par OTP seul (sans mot de passe) : envisageable mais coûteuse en SMS ⚠ (décision D-05).

## 6. Rôles et permissions

### Modèle

- `Role` : rôles globaux (`client`, `professional`, `trainer`, `learner`, `verifier`, `moderator`, `admin`).
- `UserRole` : association avec statut (`active`, `suspended`, `revoked`), `granted_by`, dates.
- Rôles **d'organisation** (`training_center`, `employer`) : ne sont pas des rôles globaux mais découlent de l'appartenance à une `Organization` de type correspondant, via `OrganizationMember.role` (`owner`, `admin`, `recruiter`, `trainer`, `member`).
- Le rôle `client` est activé par défaut à l'inscription.
- `is_staff` / `is_superuser` Django réservés au back-office technique.

### Mécanisme

- Classes DRF : `IsAuthenticatedAndActive`, `HasRole("professional")`, `HasAnyRole(...)`, `IsOrgMember(roles=[...])`, `IsOwner`, `IsParticipant` (conversation), `IsStaffRole("verifier")`.
- Chaque ViewSet déclare explicitement `permission_classes` ; une permission par défaut **refuse** (`DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]`, les endpoints publics l'assouplissent explicitement).
- Les querysets sont **filtrés par utilisateur** (`get_queryset`) : un objet non autorisé renvoie **404**, pas 403 (pas de fuite d'existence).
- Tests systématiques : pour chaque endpoint, test anonyme / mauvais rôle / non-propriétaire / propriétaire / staff.

### Matrice résumée

| Action | Visiteur | Client | Pro | Formateur | Apprenant | Membre org. | Vérificateur | Modérateur | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Rechercher pros / formations / offres | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Voir coordonnées d'un pro | ⚠ D-07 | selon préférences du pro | | | | | | | ✅ |
| Publier une demande de service | | ✅ | ✅* | | | | | | |
| Répondre par devis | | | ✅ | | | | | | |
| Gérer profil pro / portfolio | | | ✅ propre | | | | | | ✅ |
| Publier une formation | | | | ✅ propre | | ✅ `owner/admin/trainer` | | | ✅ |
| Valider une compétence | | | | ✅ ses apprenants | | ✅ `trainer` | | | |
| S'inscrire à une formation | | | | | ✅ | | | | |
| Publier offre / mission | | | | | | ✅ `owner/admin/recruiter` | | | ✅ |
| Postuler | | | ✅ | | ✅ | | | | |
| Lire justificatifs privés | | | | | | | ✅ assignés | | ✅ |
| Décider d'une vérification | | | | | | | ✅ | | ✅ |
| Traiter signalements / avis | | | | | | | | ✅ | ✅ |
| Gérer référentiels, rôles staff | | | | | | | | | ✅ |
| Lire journal d'audit | | | | | | | | | ✅ |

\* Un professionnel est aussi client (rôle `client` actif par défaut).

## 7. Recherche et géographie

- **Plein texte** : colonne `search_vector` (`tsvector`, configuration `french` + `unaccent`) sur le profil pro, alimentée par le service de mise à jour du profil ; index GIN. **Trigrammes** (`pg_trgm`) pour la tolérance aux fautes sur les noms de métiers.
- **Filtres hiérarchiques** : chaque `Locality` stocke ses ancêtres dénormalisés (`region_id`, `prefecture_id`, `commune_id`) → filtre « dans la région X » sans requête récursive.
- **Distance** : `ProfessionalProfile.location` (`PointField`, SRID 4326, `geography=True`), index GiST, `ST_DWithin` + tri par distance. Uniquement si le point existe ; sinon le profil reste trouvable par localité mais n'apparaît pas sur la carte.
- **Provenance du point** obligatoire : `user_pin` (posé par l'utilisateur sur la carte), `device_gps` (consentement explicite), `locality_centroid` (centre d'une localité **issu d'une source documentée**). Jamais de point généré.
- **Confidentialité** ⚠ D-08 : affichage public à précision réduite (quartier) par défaut ; position exacte uniquement si le pro le choisit (atelier, boutique).
- **Classement explicable** : score = pertinence texte + bonus proximité + bonus disponibilité + bonus vérification + note bayésienne (pondérée par le nombre d'avis). Les poids sont des paramètres administrables et documentés ; la réponse API indique les critères de tri appliqués.
- Moteur externe (Meilisearch, OpenSearch) **non retenu** au MVP ; réévalué si p95 > 500 ms sur la recherche.

## 8. Fichiers et médias

| Type | Stockage | Accès | Limites |
|---|---|---|---|
| Photo de profil, portfolio, demande | bucket **public** (préfixe `public/`) | URL directe des variantes | image ≤ 8 Mo avant compression ; JPEG/PNG/WebP/HEIC |
| Vidéo portfolio ⚠ D-10 | bucket public | URL directe | ≤ 50 Mo, MP4/WebM, ≤ 60 s |
| Justificatifs de vérification | bucket **privé** | URL présignée 5 min, après contrôle de permission + entrée d'audit | ≤ 10 Mo ; PDF/JPEG/PNG |
| CV | bucket privé | URL présignée pour le recruteur concerné | ≤ 5 Mo ; PDF |
| Pièces jointes messagerie (futur) | bucket privé | participants uniquement | à définir |

- **Côté client** : compression avant envoi (canvas natif, côté le plus long 1600 px, WebP/JPEG qualité 0,8) — pas de dépendance supplémentaire.
- **Côté serveur** : vérification du type réel (signature binaire + `Pillow.verify()`), renommage UUID, **suppression EXIF**, génération asynchrone de variantes WebP (320, 800, 1600 px).
- **Antivirus** : ClamAV en option (service Docker) pour les justificatifs et CV, activé en production si les ressources le permettent.
- Dev : **MinIO** dans Docker Compose.

## 9. Messagerie et notifications

- Phase 4 : REST + **polling léger** (TanStack Query, intervalle adaptatif, arrêté en arrière-plan).
- Une conversation est créée **dans un contexte** (demande, devis, candidature, inscription) ou en contact direct si le pro l'autorise ; limitation anti-spam (nouvelles conversations / jour).
- `MessageAttachment` modélisé dès le départ (`kind`: `image`, `document`, `audio`) mais désactivé par paramètre tant que non livré.
- WebSocket (Channels) ajouté quand le flux REST est stable : groupes par conversation et par utilisateur, authentification par ticket court émis par l'API.
- Notifications : enregistrement in-app (`Notification`) + canaux selon préférences (SMS limité aux événements critiques pour contenir les coûts ; e-mail si renseigné ; Web Push plus tard).

## 10. Frontend

### Navigation

- Mobile : barre inférieure **Accueil · Explorer · Formation · Emploi · Profil**.
- En-tête mobile : icônes **Messages** et **Notifications** (avec compteurs) ; bouton flottant **Publier une demande** sur Accueil et Explorer.
- Desktop : barre supérieure avec les mêmes entrées + menus.

### Routes principales (MVP)

| Route | Page | Accès |
|---|---|---|
| `/` | Accueil | public |
| `/explorer` | Recherche pros (liste / carte) | public |
| `/pros/:slug` | Profil public pro | public |
| `/formations`, `/formations/:id` | Catalogue, fiche | public |
| `/emploi`, `/emploi/:id` | Offres et missions, fiche | public |
| `/connexion`, `/inscription`, `/verification`, `/mot-de-passe-oublie` | Auth | anonyme |
| `/profil` | Tableau de bord personnel, rôles | connecté |
| `/profil/pro`, `/profil/portfolio` | Édition pro | rôle pro |
| `/demandes`, `/demandes/nouvelle`, `/demandes/:id` | Demandes / devis | connecté |
| `/messages`, `/messages/:id` | Messagerie | connecté |
| `/notifications` | Notifications | connecté |
| `/organisation/:id/...` | Espace organisation | membre |
| `/admin/...` | Back-office métier ⚠ D-03 | staff |

Les routes protégées sont **une commodité d'affichage** : l'API refuse indépendamment.

### Identité configurable

- `PlatformSetting` (backend, éditable par l'admin) : nom, slogan, logo, couleurs, contacts, liens légaux. Exposé par `GET /api/v1/platform/config/` (public, mis en cache).
- `src/config/brand.ts` : valeurs par défaut utilisées avant chargement / hors ligne.
- Couleurs injectées en **variables CSS** (`--color-primary`, `--color-accent`…) consommées par Tailwind 4 (`@theme`) → changement sans rebuild.
- Palette provisoire : vert profond `#1F5E3B`, orange chaud `#E8892B`, blanc cassé `#FAF7F0`, texte `#1E2A24` (contrastes AA à vérifier en phase 1).

### Faible connectivité

- PWA : coque applicative et référentiels (catégories, localités) en cache ; pages consultées récemment disponibles hors ligne.
- Brouillons de formulaires (demande, profil) sauvegardés localement.
- File d'envoi des mutations hors ligne **uniquement** pour les actions idempotentes (brouillons) ; les actions engageantes (accepter un devis) exigent une connexion.
- Budget de poids : JS initial < 200 Ko gzip ; chargement différé des pages et de Leaflet.

### Formatage local

- FCFA : `Intl.NumberFormat('fr-TG')` → « 15 000 FCFA » ; montants stockés en entiers.
- Téléphones : saisie locale (`90 12 34 56`) convertie en E.164 (`+22890123456`).

## 11. Internationalisation

- Backend : `gettext` pour messages et erreurs ; `LANGUAGES` = fr, puis ewe (`ee`), mina (`gej`), kabiyè (`kbp`). Django ne fournit pas de locale pour ces langues → déclaration dans `LANG_INFO` personnalisée.
- Référentiels : champ `name` (fr) + `translations` (JSON `{ "ee": "...", "kbp": "..." }`), avec repli sur le français.
- Frontend : `react-i18next`, fichiers JSON par langue, chargés à la demande.
- Contenu saisi par les utilisateurs : non traduit (traduction automatique = phase 8).

## 12. Sécurité

| Menace | Mesure |
|---|---|
| Accès non autorisé | Permissions DRF + querysets filtrés + 404 ; tests de permissions par endpoint |
| Injection SQL | ORM exclusivement ; SQL brut interdit sauf revue (requêtes paramétrées) |
| XSS | React échappe par défaut ; `dangerouslySetInnerHTML` interdit ; texte brut côté API (pas de HTML utilisateur) ; CSP stricte via Nginx |
| CSRF | API en Bearer ; cookie refresh `SameSite=Strict` + en-tête requis |
| Force brute | Throttling DRF par portée (login, OTP, inscription) + verrouillage progressif par numéro |
| Fichiers malveillants | Signature binaire, taille, renommage, bucket privé, antivirus optionnel |
| Fuite de données | Serializers publics distincts ; champs privés jamais dans les réponses publiques (tests dédiés) |
| Énumération de comptes | Réponses identiques à l'inscription / récupération que le numéro existe ou non |
| Secrets | `.env` (jamais commité), `.env.example` fourni ; `SECRET_KEY` obligatoire en prod |
| En-têtes | HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, CSP |
| Erreurs | Gestionnaire d'exceptions DRF unifié : `{code, message, fields}` ; aucune trace en prod |
| Audit | `AuditLog` en ajout seul (aucune permission de modification ou suppression) |
| Sauvegardes | `pg_dump` quotidien chiffré vers stockage distinct, rétention 30 j, **test de restauration** mensuel |

## 13. Environnements

| Environnement | Exécution | Particularités |
|---|---|---|
| Développement | `docker compose up` : db (PostGIS), redis, minio, backend, worker, beat, frontend (Vite) | SMS console, `DEBUG=True`, données de démo étiquetées |
| Test / CI | pytest avec base PostGIS de test ; Vitest ; Playwright sur la pile Compose | Paramètres `config.settings.test` |
| Production | `docker-compose.prod.yml` : nginx, backend (uvicorn), worker, beat, db, redis ; S3 externe ⚠ | `DEBUG=False`, HTTPS, refus du SMS console |

Sur ce poste Windows, PostGIS, GDAL et Redis ne sont pas installés : le backend est exécuté **dans Docker** (image Debian avec GDAL/GEOS/PROJ). Le frontend peut tourner nativement (Node 24 présent) ou dans Docker (décision D-02).

## 14. Extensibilité prévue

- **Abonnements** : fonction unique `entitlements.has_feature(user_or_org, "portfolio_extended")` appelée partout où une limite freemium existe ; au MVP, une table de plans en configuration et tout le monde est « Gratuit ». Aucun paiement développé.
- **Paiements** : interface `PaymentProvider` réservée (Flooz, Mixx by Yas, cartes) — rien n'est implémenté avant la phase 8.
- **Marketplace** : app ajoutée en phase 8, réutilise `locations`, `professions`, `reviews.Report`, `messaging` (contexte `listing`).
- **IA** : appels uniquement sur données de la plateforme, résultats renvoyés comme suggestions traçables ; jamais de création de contenu présenté comme réel.
