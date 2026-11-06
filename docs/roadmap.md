# Feuille de route

> Chaque phase se termine par : tests exécutés (résultats réels consignés), corrections, rapport de fin de phase (fichiers créés/modifiés, commandes, migrations, limites, prochaines étapes) et **validation explicite** avant la phase suivante.
> Les identifiants entre crochets renvoient à `exigences.md`.

## Vue d'ensemble

```mermaid
flowchart LR
    P0[0 Cadrage] --> P1[1 Fondations] --> P2[2 Comptes & rôles] --> P3[3 Profils & recherche]
    P3 --> P4[4 Services & devis]
    P4 --> P5[5 Formations]
    P4 --> P6[6 Emploi & missions]
    P5 --> P7[7 Admin & vérification]
    P6 --> P7
    P7 --> PIL{{Pilote Lomé}}
    PIL --> P9[9 Tests & production]
    P9 --> P8[8 Avancé]
```

Le **MVP pilotable** correspond à la fin de la phase 7 (cahier § 14.2). La phase 9 (durcissement, mise en production) précède en pratique la phase 8 (fonctions avancées), qui démarre sur la base des retours du pilote.

---

## Phase 0 — Cadrage *(en cours)*

- Synthèse des exigences, architecture, modèle de données, API, décisions.
- **Livrables** : `docs/exigences.md`, `architecture.md`, `database.md`, `api.md`, `roadmap.md`, `decisions-techniques.md`.
- **Sortie** : validation des décisions ouvertes (`decisions-techniques.md` § 2).

## Phase 1 — Fondations techniques *(terminée le 2026-10-31 — rapport : `phase-1.md`)*

> Écarts par rapport au plan ci-dessous : Redis/Celery/MinIO reportés en phase 3 (DT-34), GeoDjango en phase 3
> (DT-35), `/platform/config/` en phase 2 avec le modèle `PlatformSetting` (identité lue depuis `.env` en attendant).

**Backend**
- Projet Django `config/` avec settings `base/dev/test/prod`, lecture `.env` (django-environ).
- App `core` : modèles abstraits, gestionnaire d'erreurs unifié, pagination, `GET /api/v1/health/`.
- **Modèle `User` personnalisé** (squelette) créé avant toute migration.
- PostgreSQL + PostGIS, migrations des extensions `postgis`, `pg_trgm`, `unaccent`.
- DRF, drf-spectacular (`/api/v1/schema/`), CORS (origines par variable d'env).
- Celery + Redis configurés (tâche de test).
- pytest + pytest-django, premier test (`health`).

**Frontend**
- Vite + React + TS + Tailwind 4, React Router, TanStack Query, RHF + Zod, Radix, lucide.
- Thème par variables CSS, `config/brand.ts`, i18n fr initialisé.
- Mise en page mobile-first : barre inférieure 5 entrées, en-tête (messages, notifications).
- **Page d'accueil** statique-structurée : recherche, catégories (états vides propres tant qu'aucune donnée réelle — **pas de faux contenus**), liens fonctionnels uniquement vers des pages existantes ; les entrées non encore livrées affichent un état « bientôt disponible » non cliquable ou sont masquées.
- Vitest + Testing Library + premier test.

**Infra**
- `docker-compose.yml` : db (PostGIS), redis, minio, backend, worker, beat, frontend.
- `Dockerfile` backend (Debian + GDAL), `.env.example`, `.gitignore`, `README.md`.
- Lint/format : ruff (Python), ESLint + Prettier (TS).

**Critères de sortie** : `docker compose up` démarre tout ; `/api/v1/health/` répond 200 avec base et Redis OK ; le frontend affiche l'accueil et consomme `/platform/config/` ; tests back et front verts.

## Phase 2 — Authentification et utilisateurs *(terminée le 2026-10-31 — rapport : `phase-2.md`)*

> Écarts : codes de rôle en majuscules et rôles `TRAINING_CENTER` / `RECRUITER` soumis à validation (DT-42, DT-43) ;
> `AuditLog` et `PlatformSetting` (`/platform/config/`) reportés en phase 3 avec les référentiels ; `SecurityLog` couvre l'authentification et les rôles.

- `accounts` complet : inscription téléphone, OTP (backend console de test identifié), connexion, refresh en cookie, déconnexion (une / toutes), récupération, changement de mot de passe et de numéro. [AUTH-01…08]
- `Role`, `UserRole`, activation/désactivation de rôles, permissions DRF réutilisables.
- `UserPreference`.
- `administration.AuditLog` + service `audit.record()` ; `PlatformSetting` + `/platform/config/`.
- Admin Django sécurisé (comptes staff) pour gérer utilisateurs, rôles, paramètres.
- Throttling (login, OTP, inscription).
- Frontend : inscription, vérification OTP, connexion, mot de passe oublié, espace « Profil » (infos, rôles, préférences), garde de routes, rafraîchissement silencieux du token.
- **Tests** : parcours d'inscription complet, OTP expiré / trop d'essais / trop d'envois, rôles multiples sur un même compte, accès refusés, énumération impossible, invalidation des sessions.

## Phase 3 — Profils, référentiels, portfolio, localisation *(terminée le 2026-10-31 — rapport : `phase-3.md`)*

> Écarts : la **recherche** (texte, filtres, carte, distance) n'était pas demandée par le prompt de phase 3 et reste à
> faire ; GeoDjango, Redis, Celery, MinIO et `PlatformSetting` toujours reportés (DT-58, DT-62, DT-63) ;
> préfectures, communes et quartiers à importer depuis une source officielle (D-11).

- Infrastructure reportée de la phase 1 : GeoDjango (GDAL dans l'image backend), Redis + Celery (traitement des images), MinIO (stockage S3 de développement).
- Reporté de la phase 2 : `administration.AuditLog` (modifications des référentiels), `PlatformSetting` + `GET /platform/config/` (identité administrable), cache Redis partagé pour la limitation de débit, purge planifiée des codes OTP et du journal.
- `locations` : modèle + **import depuis une source validée** (D-11) ; quartiers de Lomé en priorité.
- `professions` : catégories, métiers, spécialités, compétences ; import initial des catégories du cahier ; gestion admin (désactivation plutôt que suppression). [REF-01…03]
- `profiles` : profil pro, métiers/spécialités, zone d'intervention, disponibilité, tarifs déclarés, indicateur de complétion, carnet `UserSkill` (déclaratif à ce stade). [PROF-01…04]
- `portfolios` : réalisations, médias, réordonnancement, compression client, variantes WebP et suppression EXIF via Celery, stockage MinIO/S3. [PORT-01…03]
- Recherche : plein texte français, filtres hiérarchiques, distance PostGIS, tri explicable, pagination, carte Leaflet/OSM, état vide. [SRCH-01…04]
- Frontend : Explorer (liste + carte), profil public, édition du profil pro pas à pas, portfolio.
- `entitlements.has_feature()` (plan gratuit seul) pour les limites de portfolio.
- **Tests** : visibilité des champs privés, recherche par distance sur données de test (fixtures de test, non publiées), import des référentiels, type/poids des fichiers.

**Démonstration** : un client trouve et consulte un professionnel.

## Phase 4 — Services, devis, messagerie, notifications, avis

> **Statut : livrée (voir [phase-4.md](phase-4.md)).** Écarts assumés : messagerie en REST + interrogation régulière (pas de WebSocket), tâches planifiées par commande de gestion au lieu de Celery, SMS/e-mail réels non branchés, test Playwright reporté.

- `services` + `quotes` : cycle de vie complet, historique, révisions de devis, expiration (Celery beat), acceptation transactionnelle. [SERV-01…05]
- `messaging` : conversations contextuelles et directes autorisées, polling, blocage, anti-spam. [MSG-01…03]
- `notifications` : in-app + SMS pour événements critiques (selon préférences et backend configuré). [MSG-04]
- `reviews` : avis liés à une interaction terminée, réponse, signalements génériques. [REV-01…04]
- Frontend : publier une demande (brouillon local), comparer les devis, fil de messages, centre de notifications, laisser un avis.
- WebSocket (Channels) pour notifications/messages **si** le REST est stable en fin de phase ; sinon reporté et documenté.
- Playwright : parcours « inscription → profil pro → demande → devis → acceptation → fin → avis ».

**Démonstration** : mise en relation et suivi complet d'une prestation.

## Phase 5 — Formations

> **Statut : livrée (voir [phase-5.md](phase-5.md)).** Écarts assumés : pas de paiement ni d'évaluations notées (hors périmètre de la phase), « suspendre » = retour en brouillon, ressources de module en texte libre, test Playwright reporté.

- `organizations` (type centre de formation) : création, membres, invitations, rôles internes. [ORG-01]
- `training` : formations, programme (modules), sessions, inscriptions avec capacité, liste d'attente, progression, présences, évaluations, attestations avec mention obligatoire, vérification publique d'attestation. [TRAIN-01…06]
- Carnet de compétences : `SkillValidation` par formateur habilité. [TRAIN-05]
- Frontend : catalogue, fiche, candidature, espace formateur/centre, suivi apprenant, carnet.

**Démonstration** : un apprenant trouve et rejoint une formation ; une compétence est validée.

## Phase 6 — Emploi et missions

> **Statut : livrée (voir [phase-6.md](phase-6.md)).** Écarts assumés : pas de visioconférence intégrée (lien externe), pas de sous-comptes recruteur, pas de paiement.

- `organizations` étendu (entreprises, `can_recruit`).
- `employment` : offres et missions, candidatures (CV privé, portfolio), présélection, entretiens/tests encadrés, statuts, clôture et expiration. [JOB-01…07]
- Disponibilité immédiate des pros pour missions (filtre et mise en avant). [PROF-03]
- Avis de collaboration après candidature acceptée. [REV-01]
- Frontend : onglet Emploi, candidature, suivi candidat, tableau recruteur.

**Démonstration** : un candidat postule et un recruteur traite sa candidature.

## Phase 7 — Administration, vérification, modération

> **Statut : livrée (voir [phase-7.md](phase-7.md)).** Écarts assumés : pas de double authentification (confirmation par mot de passe seulement), pas de textes d'aide éditables, demandes de vérification d'organisation et de qualification pas encore accessibles depuis les écrans correspondants.

- `verification` : demandes identité / qualification / organisation, justificatifs privés, file des agents, décisions motivées, demande de complément, historique, badges précis. [VERIF-01…05]
- Back-office métier (D-03) : utilisateurs, rôles, référentiels, organisations, formations, offres, signalements, modération des avis, paramètres, textes d'aide et politiques. [ADM-01…05]
- Statistiques : indicateurs du cahier § 15.2, filtres période / zone. [ADM-03]
- Journal d'audit consultable. [ADM-04]
- Sauvegarde + **test de restauration** documenté.
- **Tests** : accès aux justificatifs (seul l'agent assigné / admin), audit de chaque consultation, conservation/purge.

**Sortie** : critères d'acceptation du MVP (exigences § 5) vérifiés → **pilote Lomé**.

## Phase 8 — Fonctionnalités avancées *(après retours du pilote)*

> **Statut : livrée (voir [phase-8.md](phase-8.md)).** Écarts assumés : aucun prestataire de paiement, d'IA ni de transcription réel branché (identifiants requis) ; langues locales préparées sans traductions ; recherche lexicale.

Ordre indicatif à arbitrer selon les retours : marketplace [MKT] → langues locales (traductions des référentiels et de l'interface) → abonnements [SUB] → paiements Mobile Money [PAY] (après choix du prestataire et validation réglementaire) → IA (recherche en langage naturel, recommandations explicables, aide à la rédaction) [AI] → recherche vocale, messages vocaux.

## Phase 9 — Tests et mise en production

- Tests fonctionnels complets, tests de sécurité (OWASP ASVS niveau 1 comme référence), tests de charge (recherche, messagerie), tests sur Android d'entrée de gamme et réseau 3G simulé.
- Durcissement : CSP, en-têtes, rotation des secrets, supervision (journaux, erreurs, disponibilité).
- Déploiement : `docker-compose.prod.yml`, HTTPS, sauvegardes automatisées, procédure de restauration.
- Documentation utilisateur (pros, clients, centres, recruteurs) et guide d'exploitation.

---

## Risques et mesures

| Risque | Impact | Mesure |
|---|---|---|
| Adoption faible par les artisans | Élevé | Inscription en 3 écrans, profil progressif, accompagnement terrain, interface légère |
| Faux profils / fausses qualifications | Élevé | OTP obligatoire, vérification par type, badges précis, signalement, contrôle humain |
| Coûts SMS | Moyen | Limites d'envoi, OTP seulement aux moments nécessaires, notifications SMS restreintes |
| Connectivité faible | Élevé | PWA, compression, brouillons, pagination, budgets de poids |
| Coût et volume des médias | Moyen | Compression client + variantes, quotas par plan, vidéo limitée (D-10) |
| Données géographiques incomplètes | Moyen | Import d'une source documentée, quartiers ajoutés progressivement par l'admin, recherche possible sans coordonnées |
| Vie privée des artisans travaillant à domicile | Élevé | Position publique approximative par défaut (D-08) |
| Conformité données personnelles (Togo) | Élevé | Avis juridique avant lancement public ; collecte minimale, consentement, durées de conservation |
| Dérive de périmètre | Élevé | Phases fermées, validation à chaque fin de phase, fonctions avancées après pilote |
| Politique d'usage des tuiles OSM | Moyen | Fournisseur de tuiles ou serveur propre en production (D-15) |
| Dépendance à un poste Windows sans PostGIS | Faible | Exécution du backend dans Docker |
