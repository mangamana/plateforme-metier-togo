# Décisions techniques

> Deux sections : **§ 1 décisions prises** (format court type ADR, révisables avec justification) et **§ 2 décisions à valider** par le porteur du projet avant ou pendant les phases indiquées.

## 1. Décisions prises

| ID | Décision | Raison | Alternatives écartées |
|---|---|---|---|
| DT-01 | Monolithe modulaire Django + frontend React séparé | Imposé ; plus simple à tester et déployer | Microservices (prématuré) |
| DT-02 | **Django 5.2 LTS**, Python 3.12 | Support long jusqu'en 2028 ; Python déjà installé | Django 6.x (support plus court) |
| DT-03 | **Modèle `User` personnalisé** avec téléphone comme identifiant, e-mail facultatif | Beaucoup d'utilisateurs sans e-mail ; impossible à changer proprement après la première migration | `User` Django par défaut |
| DT-04 | UUID comme clé primaire des entités utilisateur ; entiers + slug pour les référentiels | Pas d'énumération d'identifiants ; URL lisibles pour les référentiels | Entiers partout |
| DT-05 | JWT d'accès court **en mémoire** + refresh en **cookie httpOnly** avec rotation et liste noire | Limite l'impact d'une faille XSS ; sessions longues sur mobile | Tokens en `localStorage` ; sessions Django pures |
| DT-06 | Hachage **Argon2** | Recommandation actuelle | PBKDF2 (défaut Django, acceptable) |
| DT-07 | Rôles globaux (`UserRole`) + rôles **d'organisation** (`OrganizationMember`) | Un centre ou une entreprise est une entité avec plusieurs membres révocables | Rôle « entreprise » porté par un compte individuel |
| DT-08 | Logique métier dans `services.py`, lectures complexes dans `selectors.py` | Vues fines, règles testables isolément | Logique dans les vues/serializers |
| DT-09 | Notifications et audit **appelés explicitement**, pas via signaux Django | Flux lisible, pas d'effets cachés | Signaux `post_save` |
| DT-10 | Objet non autorisé ⇒ **404** | Ne révèle pas l'existence des ressources privées | 403 |
| DT-11 | Montants en **entiers FCFA** (`*_xof`) | Le FCFA n'a pas de subdivision ; pas d'erreurs d'arrondi | Décimaux |
| DT-12 | Recherche **PostgreSQL** (plein texte français + trigrammes + PostGIS) | Suffisant au volume du pilote ; aucune infrastructure en plus | Elasticsearch / Meilisearch (réévalué si p95 > 500 ms) |
| DT-13 | Ancêtres dénormalisés sur `Locality` | Filtres région/préfecture/commune sans requêtes récursives | Arbre MPTT (dépendance supplémentaire) |
| DT-14 | Provenance obligatoire de toute coordonnée (`location_source`) | Exigence « ne jamais inventer de coordonnées » | — |
| DT-15 | Historique de statut : une table par entité (`StatusHistoryBase` abstraite) | Intégrité référentielle, requêtes simples | Table générique avec `GenericForeignKey` |
| DT-16 | Avis rattaché par **clé étrangère** à un devis, une inscription ou une candidature terminés (contrainte `CHECK`) | Faux avis impossibles par construction | Avis libres modérés a posteriori |
| DT-17 | Messagerie : REST + polling d'abord, WebSocket ensuite | Livrer une fonction simple qui marche avant le temps réel | WebSocket dès le départ |
| DT-18 | Conversations rattachées à un **contexte** | Limite le spam ; le contact direct reste possible si le pro l'autorise | Messagerie ouverte à tous |
| DT-19 | Stockage S3 : bucket public (médias vitrines) + bucket **privé** (justificatifs, CV) avec URL présignées 5 min | Protection des documents sensibles | Fichiers servis par Django |
| DT-20 | Compression d'image côté client par canvas natif + variantes WebP côté serveur, **suppression EXIF** | Données mobiles ; vie privée (GPS dans les photos) | Bibliothèque de compression JS (dépendance inutile) |
| DT-21 | SMS derrière une interface ; backend console **nommé « test »**, bloqué hors `DEBUG` | Jamais de faux envoi présenté comme réel | Simulation silencieuse |
| DT-22 | Identité de marque en base (`PlatformSetting`) + couleurs en variables CSS | Nom/logo/couleurs modifiables sans redéploiement | Constantes dans le code |
| DT-23 | Composants : primitives **Radix UI** + composants maison (approche « shadcn ») + Tailwind | Accessibilité garantie, design propre au projet | MUI / Ant Design (lourds, style imposé) |
| DT-24 | Types TypeScript **générés depuis le schéma OpenAPI** | Un seul contrat back/front | Types écrits à la main |
| DT-25 | Carte : Leaflet + react-leaflet, chargée à la demande | Léger, compatible OSM | MapLibre GL (plus lourd en WebGL sur Android modestes) |
| DT-26 | Offres d'emploi et missions dans une **même table `Opportunity`** avec `type` | Mêmes candidatures, statuts et filtres ; routes `/jobs/` et `/missions/` restent distinctes côté API | Deux tables `JobOffer` / `Mission` (cahier § 8 les liste séparément ; regroupement justifié par la duplication évitée) |
| DT-27 | `UserSkill` rattaché à l'utilisateur (pas au profil pro) | Un apprenant a un carnet sans être professionnel ; le profil pro affiche les mêmes compétences | Compétences portées par le profil pro uniquement |
| DT-28 | App `core` ajoutée à la liste du cahier | Socle commun (modèles abstraits, erreurs, pagination) sans dupliquer | Code commun dans `accounts` |
| DT-29 | App `marketplace` **créée seulement en phase 8** | Règle « ne pas développer prématurément » ; la place est réservée dans l'architecture | App vide dès la phase 1 |
| DT-30 | Freemium : fonction unique `has_feature()` + plan `free` unique au MVP | Extensible sans développer les paiements | Tables de paiement anticipées |
| DT-31 | Langues locales : codes `ee` (ewe), `gej` (gen/mina), `kbp` (kabiyè) déclarés dans `LANG_INFO` | Django ne fournit pas ces locales | — |
| DT-32 | Qualité de code : ruff (Python), **oxlint** (TS, fourni par le modèle Vite actuel), hooks pre-commit plus tard | Conventions homogènes, outil plus rapide et sans configuration | ESLint + Prettier (prévu en phase 0, remplacé en phase 1) |
| DT-33 | Settings nommés `base / development / production / test` | Nommage demandé en phase 1 ; `test` ajouté pour des tests proches de la production (DEBUG désactivé) | `dev / prod` |
| DT-34 | **Redis, Celery et MinIO reportés** (phase 3) | Aucune tâche asynchrone ni stockage S3 en phase 1 : pas de service sans usage | Inclus dès la phase 1 (prévu en phase 0) |
| DT-35 | PostGIS **installé et vérifié** dans la base dès la phase 1 (migration `core.0001`), mais moteur Django PostgreSQL standard ; **GeoDjango (GDAL) activé en phase 3** | Évite d'alourdir l'image backend avant d'en avoir besoin ; l'état réel de PostGIS est exposé par `/api/v1/health/db/` | GeoDjango dès la phase 1 |
| DT-36 | Client HTTP **Axios** (`src/services/api.ts`) | Imposé par le prompt de phase 1 | Enveloppe `fetch` (prévue en phase 0) |
| DT-37 | React Router **7.x** (et non 8.x, dernière version publiée) | Version stable maîtrisée ; la v8 est trop récente pour garantir l'API | React Router 8 |
| DT-38 | Primitives Radix UI **non installées** en phase 1 | Aucun composant interactif complexe (dialogue, menu) pour l'instant ; ajout quand nécessaire | Installation anticipée |
| DT-39 | Ports de développement **5440 / 8010 / 5173** | 5432, 5433 et 8000 sont déjà occupés sur le poste de développement (PostgreSQL local, autres projets Docker) ; tous configurables dans `.env` | 5432 / 8000 |
| DT-40 | Police système (pas de police web) | Aucun téléchargement supplémentaire sur réseau limité ; Roboto est native sur Android | Police Google Fonts |
| DT-41 | Modules non livrés : page « Bientôt disponible » explicite | Aucun lien mort, aucune fausse fonctionnalité | Liens masqués ou désactivés |
| DT-42 | Codes de rôle en **MAJUSCULES** (`CLIENT`, `PROFESSIONAL`…) et 9 rôles dont `TRAINING_CENTER` et `RECRUITER` | Exigence du prompt de phase 2 ; codes stables partagés backend/frontend | Codes en minuscules de la phase 0 |
| DT-43 | `TRAINING_CENTER` et `RECRUITER` : rôles **individuels soumis à validation** en phase 2 ; ils autoriseront la création d'organisations en phases 5–6 | Le prompt les impose comme rôles ; les organisations n'existent pas encore | Rôles portés uniquement par `OrganizationMember` (phase 0) |
| DT-44 | Trois modes d'attribution administrables : `SELF_SERVICE` (demande tracée et auto-approuvée), `REQUIRES_APPROVAL`, `ADMIN_ONLY` ; `ADMIN` réservé aux super-utilisateurs | Une seule mécanique (RoleRequest) pour tracer toutes les activations | Activation directe sans trace |
| DT-45 | Rôles créés par **migration de données** (0003) + commande idempotente `seed_roles` | Les rôles existent dès `migrate`, sans étape oubliable | Commande seule |
| DT-46 | **Version de jeton** (`User.token_version`, claim `tv`) vérifiée à chaque requête | Invalide immédiatement les access tokens après changement de mot de passe ou déconnexion globale, sans attendre leur expiration | Liste noire des access tokens (coûteuse) |
| DT-47 | CSRF : `SameSite=Strict` + chemin `/api/v1/auth/` + en-tête `X-Requested-With` exigé sur `refresh/` et `logout/` | Simple, sans jeton CSRF à synchroniser entre domaines | Double-submit cookie CSRF |
| DT-48 | Fournisseurs SMS : `SimulatedSmsBackend` (dev, interdit en prod) et `DisabledSmsBackend` (défaut) ; code de test exposé seulement si `OTP_DEV_EXPOSE_CODE=True` avec le simulateur | Jamais de faux envoi ; code jamais journalisé (exigence) | Écriture du code dans les journaux de développement |
| DT-49 | Inscription : session ouverte immédiatement, téléphone « non vérifié » jusqu'à la saisie du code ; les rôles soumis à validation exigent un téléphone vérifié | Parcours court sur mobile ; le contrôle porte sur les actions sensibles | Connexion impossible avant vérification |
| DT-50 | Verrouillage par numéro calculé depuis `SecurityLog` (base de données) | Fonctionne avec plusieurs processus sans Redis | Compteur en cache local |
| DT-51 | `SecurityLog` dans `accounts` (événements d'authentification et de rôles) ; l'`AuditLog` général reste prévu dans `administration` | Exigence du prompt ; périmètre clair | Un seul journal |
| DT-52 | Signal `core.signals.access_denied` émis par le gestionnaire d'erreurs, journalisé par `accounts` | Journaliser les 403 sans que `core` dépende d'une app métier | Journalisation dans chaque vue |
| DT-53 | Frontend : session dans `services/session.ts`, renouvellement unique partagé, `ProtectedRoute` seul point de redirection après déconnexion/expiration, `GuestRoute` ne redirige que l'utilisateur déjà connecté en arrivant | Évite les redirections concurrentes (bug détecté par les tests) | Redirections depuis le contexte d'authentification |
| DT-54 | `pytest --ds=config.settings.test` dans `pyproject.toml` | La variable `DJANGO_SETTINGS_MODULE` du conteneur (development) était prioritaire : les tests de phase 1 tournaient avec les réglages de développement | `DJANGO_SETTINGS_MODULE` dans `[tool.pytest]` seul |
| DT-55 | Vitest : `maxWorkers: 2`, délai des attentes asynchrones 3 s | Suite stable sur une machine chargée (Docker en parallèle) ; constat : échecs aléatoires par dépassement de délai à 8 processus | Parallélisme maximal |
| DT-56 | Localités : pays + 5 régions (ISO 3166-2:TG) seulement ; reste importé par `import_locations` avec `--source` obligatoire ; saisie libre du quartier en attendant | Interdiction d'inventer un découpage ; D-11 sans réponse | Liste de préfectures saisie de mémoire |
| DT-57 | Un seul modèle `Location` hiérarchique (types + parents autorisés) | Découpage togolais variable (cantons, arrondissements) et extension à d'autres pays | Tables Région/Préfecture/Commune |
| DT-58 | Coordonnées en décimales ; GeoDjango reporté à la recherche par distance | Pas de besoin géographique en phase 3 ; GDAL casserait l'exécution hors Docker sous Windows | GeoDjango dès la phase 3 |
| DT-59 | Stockage privé distinct (`STORAGES["private"]`, hors `MEDIA_ROOT`) servi par une vue contrôlée | Documents sensibles jamais accessibles par URL | Fichiers privés sous `/media/` avec noms aléatoires |
| DT-60 | Images réencodées en WebP (copie des pixels → zéro métadonnée), traitement synchrone | Sécurité (fichiers piégés, GPS) et données mobiles ; pas encore de Celery | Stockage de l'original |
| DT-61 | Type réel détecté par signature binaire (sans `python-magic`) | Aucune dépendance système ; formats peu nombreux | python-magic |
| DT-62 | S3 préparé (API `STORAGES`) mais non activé ni annoncé | Non testable sans fournisseur ; pas d'intégration non testée | MinIO en phase 3 |
| DT-63 | Redis / Celery toujours reportés | Aucun traitement asynchrone indispensable (images < 1 s) | Ajout en phase 3 comme prévu en phase 0 |
| DT-64 | Compétences : nom normalisé unique + autocomplétion `pg_trgm` + compétences proposées « à examiner » | Éviter les doublons sans bloquer l'utilisateur | Création libre / liste fermée |
| DT-65 | Complétion (remplissage) distincte des conditions de publication (minimum) | Publier tôt sans tout remplir | Seuil de complétion pour publier |
| DT-66 | Publication exige un téléphone vérifié | Limiter les faux profils publics | Publication sans vérification |
| DT-67 | Slug généré une fois, jamais modifié | Pas de liens publics cassés | Slug recalculé |
| DT-68 | Organisations : une par propriétaire ; rôle `TRAINING_CENTER` requis pour le type « centre de formation » | Cohérence avec DT-43 ; membres multiples plus tard | Plusieurs organisations dès maintenant |
| DT-69 | `AuditLog` (app `administration`) pour suspensions, vérifications, décisions ; historique natif Django pour les référentiels | Traçabilité des actions sensibles | — |
| DT-70 | Pages de la phase 3 chargées à la demande | JS initial 190,9 Ko gzip (< 200 Ko) | Tout dans le bundle initial |

## 2. Décisions à valider

Recommandation en **gras**. Les décisions marquées 🔴 bloquent la phase 1.

### 🔴 D-01 — Dépôt git
Le dépôt git actuel a pour racine `C:\Users\DELL` (tout le dossier utilisateur), pas le projet. Risque de commiter des fichiers personnels (`.ssh`, `NTUSER.DAT`, etc.).
**Recommandation : initialiser un dépôt dédié dans `PLATEFORME-METIERS-TOGO/`** (et, séparément, vérifier si le dépôt du dossier utilisateur est voulu).

### 🔴 D-02 — Environnement de développement
PostGIS, GDAL et Redis ne sont pas installés localement ; Docker 29 l'est.
**Recommandation : backend, base, Redis et MinIO dans Docker ; frontend au choix en natif (Node 24) ou dans Docker.**
Alternative : installation native de PostGIS + OSGeo4W (GDAL) sous Windows — plus fragile.

### 🔴 D-03 — Back-office
- A. Django Admin uniquement (rapide, interface technique).
- B. Back-office React entièrement sur mesure (plus long).
- C. **Hybride : Django Admin réservé aux super-administrateurs techniques (référentiels, dépannage) dès la phase 2 + espace React `/admin` pour les flux métier (vérification, modération, statistiques) en phase 7.** Recommandé : les agents et modérateurs ont besoin d'écrans de travail simples et restreints à leur rôle.

### D-04 — Prestataire SMS / OTP *(avant la phase 2 en production, pas bloquant en développement)*
Aucun prestataire choisi. Critères : couverture Moov Africa Togo et Yas (ex-Togocom), prix par SMS, identifiant d'expéditeur alphanumérique, API HTTP, accusés de réception. À comparer : agrégateurs locaux et internationaux. Tant que non choisi : backend console de test uniquement.

### D-05 — Mode de connexion
**Recommandation : téléphone + mot de passe ; OTP à l'inscription, à la récupération et au changement de numéro.** La connexion par OTP seul est plus simple pour certains utilisateurs mais multiplie les coûts SMS.

### D-06 — Politique d'inscription des professionnels *(cahier, annexe A)*
- **Inscription libre avec vérification progressive (recommandé)**, badges précis et signalement ;
- validation préalable avant publication du profil ;
- accompagnement par des agents de terrain (compatible avec les deux premières).

### D-07 — Visibilité des coordonnées des professionnels
**Recommandation : profils et portfolios visibles sans compte ; téléphone/WhatsApp révélés uniquement aux utilisateurs connectés et selon les préférences du pro**, avec limite de révélations par jour (anti-collecte).

### D-08 — Précision de la localisation publique
**Recommandation : position publique approximative (niveau quartier) par défaut ; position exacte seulement si le pro le choisit (atelier, boutique).** La distance est calculée sur le point réel, mais seul le point approximatif est renvoyé publiquement.

### D-09 — Devis non retenus
**Recommandation : à l'acceptation d'un devis, les autres passent automatiquement à « non retenu » et leurs auteurs sont notifiés.**

### D-10 — Vidéos du portfolio
- **Téléversement direct limité (≤ 60 s, ≤ 50 Mo, sans transcodage au MVP) — recommandé** ;
- liens externes (YouTube, Facebook) uniquement — coût de stockage nul mais dépendance externe ;
- les deux.

### D-11 — Source des données géographiques
Il faut une liste officielle et à jour des régions, préfectures, communes (et quartiers de Lomé pour le pilote). **Merci d'indiquer une source de référence ou un fichier** (décret de découpage, INSEED, mairie du Grand Lomé). Sans source validée, seules les régions seront chargées et le reste sera saisi par l'administration. Les centroïdes viendront d'OpenStreetMap (identifiant OSM conservé) ou resteront vides.

### D-12 — Moment de la vérification d'identité
Le prompt place la vérification en phase 7 ; le cahier en fait un élément de confiance du MVP.
**Recommandation : conserver la phase 7 mais ne pas ouvrir le pilote public avant sa livraison.**

### D-13 — Certifications officielles
**Recommandation : le type « certification officielle » n'est sélectionnable que par une organisation vérifiée ayant fourni une référence d'agrément ; sinon seules les attestations (participation, compétences) sont possibles, avec la mention « n'est pas un diplôme d'État ».**

### D-14 — Qui peut publier des offres et missions ?
**Recommandation : uniquement les organisations (entreprise, centre, coopérative, association).** Un artisan qui cherche un renfort crée une organisation simplifiée (« atelier »). Les particuliers passent par les demandes de service.

### D-15 — Tuiles cartographiques en production
La politique d'usage des serveurs de tuiles d'OpenStreetMap interdit un usage applicatif intensif. **Recommandation : tuiles OSM publiques en développement ; en production, un fournisseur de tuiles basé sur OSM (offre gratuite ou payante) ou un serveur de tuiles auto-hébergé**, à choisir avant la phase 9.

### D-16 — Conservation des justificatifs
**Recommandation : suppression des fichiers d'identité 90 jours après la décision (seule la décision et ses métadonnées sont conservées)**, sous réserve de l'avis juridique sur la protection des données au Togo.

### D-17 — Métiers prioritaires du pilote de Lomé *(cahier, annexe A)*
Toutes les catégories seront disponibles techniquement ; il faut une **liste de 10 à 20 métiers mis en avant** pour l'accueil et la prospection terrain.

### D-18 — Hébergement *(avant la phase 9)*
Localisation des données (Togo, Afrique de l'Ouest, Europe), fournisseur S3, budget. Impacte la latence et la conformité.

### D-19 — Nom, logo, domaine
Hors technique mais nécessaires avant le lancement ; aucun blocage pour le développement (configuration centralisée).

### DT-71 — Messagerie en REST avec interrogation régulière
Pas de WebSocket en phase 4 : pas de Redis ni de couche ASGI dédiée en développement, et le REST suffit pour un volume pilote. Intervalles : 8 s (conversation ouverte), 30 s (compteurs). Le contrat REST reste valable si Channels est ajouté.

### DT-72 — Tâches planifiées par commande de gestion
`manage.py run_scheduled_tasks` (expiration, rappels à envoi unique) plutôt que Celery : une dépendance et un conteneur en moins. À planifier côté hébergement ; Celery pourra l'appeler plus tard.

### DT-73 — Une proposition acceptée par demande, garantie par la base
Contraintes SQL partielles (une active par professionnel/demande ; une acceptée par demande) + verrou de ligne dans la transaction d'acceptation. Les autres propositions sont refusées avec un motif explicite.

### DT-74 — Notifications honnêtes
Canal « dans l'application » toujours présent ; SMS seulement avec fournisseur réel et option activée ; e-mail indisponible. L'API refuse d'activer un canal indisponible.

### DT-75 — Confidentialité des conversations
Participants uniquement (404 pour les autres, administrateurs inclus). Lecture administrative possible seulement avec un signalement ouvert, par un administrateur de plateforme, avec inscription au journal d'audit.

### DT-76 — Avis vérifiés
Un avis par prestation terminée, par le client concerné, sous 60 jours (`REVIEW_WINDOW_DAYS`) ; masquage par la modération sans suppression ; les avis masqués sont exclus de la moyenne.

### DT-77 — Les catégories de formation réutilisent le référentiel des métiers
`ProfessionCategory` (déjà administrable dans Django Admin) sert aussi de catégorie professionnelle des formations : pas de doublon à maintenir, et le même référentiel relie métiers, compétences et formations.

### DT-78 — Une application `training`, centres via `OrganizationMember`
Formations, candidatures, modules, séances, présences, compétences acquises, attestations et signalements vivent dans `apps/training`. Le rattachement de formateurs à un centre ajoute `OrganizationMember` (invitation puis acceptation) dans `organizations`, sans modifier `OrganizationProfile`.

### DT-79 — Places, liste d'attente et statut « Complète »
Une place est consommée par une candidature **acceptée** (verrou de ligne à la décision). `COMPLÈTE` est calculé (acceptés ≥ places) : on ne peut plus postuler ; le formateur peut placer manuellement un candidat en liste d'attente et l'accepter si une place se libère.

### DT-80 — Progression honnête
Progression = modules **disponibles** terminés / modules **disponibles**. Sans module : `percentage = null` (« aucun module défini »), jamais 0 % ni 100 % artificiel.

### DT-81 — Attestations : contenu figé, vérification publique, mention non officielle
Le contenu est copié à la délivrance (`snapshot`) ; le PDF (reportlab) et la page de vérification en sont issus. Identifiant aléatoire `ART-XXXXX-XXXXX` (alphabet sans caractères ambigus). Mention obligatoire : document de suivi, ni diplôme ni certification reconnue par l'État. Une attestation se délivre seulement après validation de la fin de formation ; l'administration peut la révoquer (le statut s'affiche à la vérification).

### DT-82 — Validation éditoriale configurable
`TRAINING_REQUIRE_APPROVAL=true` envoie chaque publication en « En attente de validation » (approbation dans l'administration) ; `false` par défaut en développement, recommandé en production.

### DT-83 — Une table pour les offres et les missions
`Opportunity` porte offres d'emploi et missions (`kind` dérivé du type) : mêmes champs, mêmes candidatures, deux rubriques d'API et d'interface. Évite deux modèles quasi identiques.

### DT-84 — La messagerie n'est pas dupliquée
`Conversation` accepte un contexte de demande de services **ou** de candidature (contrainte « exactement un »). Les règles de blocage, de lecture et de signalement restent communes.

### DT-85 — Besoin urgent : visible, jamais avantageux
L'urgence est un drapeau d'affichage et un filtre ; aucun tri ne la favorise. Les stages et apprentissages portent toujours un avertissement et ne sont jamais présentés comme des emplois ordinaires.

### DT-86 — Disponibilité étendue sans casser l'existant
Trois statuts (`FROM_DATE`, `PART_TIME`, `MISSIONS_ONLY`) et `available_from` s'ajoutent aux statuts existants ; la recherche réservée aux recruteurs n'expose que des données publiques de profils publiés.

## 3. Journal des modifications

| Date | Décision | Changement |
|---|---|---|
| 2026-10-30 | — | Création du document (phase 0) |
| 2026-10-31 | D-01, D-02 | Appliquées en phase 1 : dépôt git dédié dans le dossier du projet ; backend et base dans Docker |
| 2026-10-31 | DT-32 à DT-41 | Ajustements de la phase 1 (voir `phase-1.md`) |
| 2026-10-31 | DT-42 à DT-55 | Phase 2 — authentification, rôles, sécurité (voir `phase-2.md`) |
| 2026-10-31 | DT-56 à DT-70 | Phase 3 — profils, référentiels, portfolio, localités, médias (voir `phase-3.md`) |
| 2026-10-31 | DT-71 à DT-76 | Phase 4 — demandes, propositions, messagerie, notifications, avis (voir `phase-4.md`) |
| 2026-11-01 | DT-77 à DT-82 | Phase 5 — formation et apprentissage (voir `phase-5.md`) |
| 2026-11-05 | DT-83 à DT-86 | Phase 6 — emploi, recrutement et missions (voir `phase-6.md`) |
