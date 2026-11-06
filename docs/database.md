# Modèle de données

> Statut : **proposition phase 0 — en attente de validation**. Les noms de tables suivent Django (`<app>_<modèle>`). Les champs détaillés seront ajustés au fil des phases ; toute modification passe par une migration et une mise à jour de ce document.

## 1. Conventions

| Sujet | Convention |
|---|---|
| Clés primaires | **UUID v4** pour les entités exposées aux utilisateurs (pas d'énumération) ; **entier** (`BigAutoField`) pour les référentiels (catégories, métiers, localités) qui ont aussi un `slug` |
| Horodatage | `created_at`, `updated_at` (UTC, `timestamptz`) sur toutes les tables via `TimeStampedModel` |
| Montants | Entiers en **FCFA (XOF)**, sans décimales : `*_xof` (`PositiveBigIntegerField`). Champ `currency` (défaut `XOF`) uniquement là où une autre devise est envisageable |
| Téléphones | E.164 (`+228XXXXXXXX`), unique, validé par `phonenumbers` |
| Statuts | `CharField` + `TextChoices`, transitions contrôlées dans `services.py` |
| Historique de statut | Table dédiée par entité héritant de `StatusHistoryBase` (`from_status`, `to_status`, `actor`, `note`, `created_at`) |
| Suppression | Pas de suppression physique des entités engageantes (demandes, devis, avis, candidatures, vérifications) : statut `archived` / `cancelled`. Les comptes sont **anonymisés** |
| Données de démo | `is_demo` (bool) sur les entités publiques ; refus de démarrage si présentes avec `ENVIRONMENT=production` |
| Traductions | `name` (fr) + `translations` (JSONB) sur les référentiels |
| Géographie | `PointField(srid=4326, geography=True)` nullable + `location_source` |
| Fichiers | Clé objet S3 + métadonnées (`content_type`, `size`, `width`, `height`, `checksum_sha256`) |

## 2. Vue d'ensemble

```mermaid
erDiagram
    USER ||--o{ USER_ROLE : possède
    ROLE ||--o{ USER_ROLE : "attribué via"
    USER ||--o| PROFESSIONAL_PROFILE : "a (si pro)"
    USER ||--o{ USER_SKILL : déclare
    SKILL ||--o{ USER_SKILL : référence
    PROFESSIONAL_PROFILE ||--o{ PROFILE_PROFESSION : exerce
    PROFESSION ||--o{ PROFILE_PROFESSION : ""
    CATEGORY ||--o{ PROFESSION : regroupe
    PROFESSION ||--o{ SPECIALTY : détaille
    LOCALITY ||--o{ LOCALITY : contient
    LOCALITY ||--o{ PROFESSIONAL_PROFILE : situe
    PROFESSIONAL_PROFILE ||--o{ PORTFOLIO_ITEM : présente
    PORTFOLIO_ITEM ||--o{ PORTFOLIO_MEDIA : contient
    USER ||--o{ SERVICE_REQUEST : publie
    SERVICE_REQUEST ||--o{ QUOTE : reçoit
    PROFESSIONAL_PROFILE ||--o{ QUOTE : propose
    USER ||--o{ ORGANIZATION_MEMBER : "membre de"
    ORGANIZATION ||--o{ ORGANIZATION_MEMBER : compte
    ORGANIZATION ||--o{ TRAINING : publie
    USER ||--o{ TRAINING : "publie (formateur)"
    TRAINING ||--o{ TRAINING_SESSION : planifie
    TRAINING_SESSION ||--o{ ENROLLMENT : accueille
    USER ||--o{ ENROLLMENT : "s'inscrit"
    ORGANIZATION ||--o{ OPPORTUNITY : publie
    OPPORTUNITY ||--o{ APPLICATION : reçoit
    USER ||--o{ APPLICATION : postule
    CONVERSATION ||--o{ MESSAGE : contient
    USER ||--o{ CONVERSATION_PARTICIPANT : participe
    USER ||--o{ VERIFICATION_REQUEST : soumet
    VERIFICATION_REQUEST ||--o{ VERIFICATION_DECISION : historise
    USER ||--o{ REVIEW : rédige
    QUOTE ||--o| REVIEW : "fonde (prestation)"
    ENROLLMENT ||--o| REVIEW : "fonde (formation)"
    APPLICATION ||--o| REVIEW : "fonde (collaboration)"
```

## 3. Comptes et rôles — `accounts`

> **Implémenté en phase 2** — modèles réels : `User`, `Role`, `UserRole`, `RoleRequest`, `PhoneVerification`, `SecurityLog`
> (`backend/apps/accounts/models.py`, détail dans [`roles-and-permissions.md`](roles-and-permissions.md) et
> [`authentication.md`](authentication.md)). Écarts avec la conception ci-dessous : `phone_verified` (et non
> `is_phone_verified`), `token_version` ajouté, `OTPChallenge` → `PhoneVerification`, `UserPreference` et le statut
> détaillé du compte (`suspended`, `anonymized`) non encore créés (`is_active` sert de suspension).

### `User` (modèle utilisateur personnalisé, **créé avant la première migration**)

| Champ | Type | Contraintes / notes |
|---|---|---|
| `id` | UUID | PK |
| `phone_number` | varchar(16) | **unique**, E.164, `USERNAME_FIELD` |
| `email` | varchar(254) | nullable, unique si présent (index partiel) |
| `password` | varchar | Argon2 |
| `first_name`, `last_name` | varchar(80) | facultatifs à l'inscription |
| `display_name` | varchar(80) | nom public |
| `avatar` | clé S3 | nullable |
| `is_phone_verified` | bool | défaut false |
| `phone_verified_at` | timestamptz | nullable |
| `status` | enum | `active`, `suspended`, `deactivated`, `anonymized` |
| `suspended_reason` | text | nullable, visible staff |
| `preferred_language` | varchar(8) | défaut `fr` |
| `is_staff`, `is_superuser` | bool | back-office technique Django |
| `last_login`, `date_joined` | timestamptz | |
| `is_demo` | bool | |

### `Role`
`id` (int), `code` (unique : `client`, `professional`, `trainer`, `learner`, `verifier`, `moderator`, `admin`), `name`, `description`, `is_self_assignable` (bool), `is_staff_role` (bool).

### `UserRole`
| Champ | Notes |
|---|---|
| `user` → User | |
| `role` → Role | |
| `status` | `active`, `suspended`, `revoked` |
| `granted_by` → User | nullable (null = auto-activation) |
| `activated_at`, `revoked_at` | |
| Contrainte | **unique (`user`, `role`)** |

### `OTPChallenge`
`id`, `phone_number`, `purpose` (`register`, `login`, `reset_password`, `change_phone`), `code_hash`, `expires_at`, `attempts`, `max_attempts`, `consumed_at`, `ip_address`, `provider_message_id`, `delivery_status`. Index (`phone_number`, `purpose`, `created_at`). Purge automatique après 30 jours.

### `UserPreference` (1–1 User)
`notify_sms`, `notify_email`, `notify_in_app`, `show_phone_publicly`, `show_whatsapp`, `whatsapp_number`, `allow_direct_messages`, `marketing_consent` (+ date).

## 4. Référentiels — `locations`, `professions`

### `Locality`

| Champ | Notes |
|---|---|
| `id` | int |
| `level` | `region`, `prefecture`, `commune`, `quarter` |
| `name`, `slug`, `translations` | slug unique par parent |
| `parent` → Locality | null pour une région |
| `region_id`, `prefecture_id`, `commune_id` | ancêtres dénormalisés (FK nullables) pour filtrer sans récursion |
| `centroid` | Point nullable — **uniquement depuis une source documentée** |
| `boundary` | MultiPolygon nullable (import futur) |
| `source` | texte : origine de la donnée (ex. décret, INSEED, OSM + id) |
| `is_active` | |
| Contraintes | unique (`parent`, `slug`) ; `CHECK` cohérence `level`/`parent` |
| Index | GiST sur `centroid` ; (`level`, `parent`) |

Hiérarchie : 5 régions (Maritime, Plateaux, Centrale, Kara, Savanes) → préfectures → communes → quartiers. Les listes officielles complètes seront importées depuis une source validée (décision D-11) ; les quartiers de Lomé en priorité pour le pilote.

### `Category`
`id`, `name`, `slug` (unique), `translations`, `description`, `icon` (nom d'icône), `order`, `is_active`.

### `Profession`
`id`, `category` → Category, `name`, `slug` (unique), `translations`, `description`, `synonyms` (array texte, pour la recherche : « tailleur » ≈ « couturier »), `is_active`, `order`.

### `Specialty`
`id`, `profession` → Profession, `name`, `slug`, `translations`, `is_active`. Unique (`profession`, `slug`).

### `Skill`
`id`, `name`, `slug` (unique), `translations`, `description`, `is_active`, M2M `professions` (une compétence peut servir plusieurs métiers : « lecture de plan »).

**Suppression** : un élément référencé n'est pas supprimé mais **désactivé** (`is_active=false`) ; suppression physique autorisée seulement s'il n'est référencé nulle part (`on_delete=PROTECT`).

## 5. Profils et compétences — `profiles`

### `ProfessionalProfile` (1–1 User, créé à l'activation du rôle `professional`)

| Champ | Notes |
|---|---|
| `id` | UUID |
| `user` | unique |
| `slug` | unique, URL publique |
| `headline` | ex. « Couturière — tenues de cérémonie » |
| `bio` | texte brut, ≤ 2000 |
| `primary_profession` → Profession | nullable tant que le profil est incomplet |
| `years_of_experience` | **déclaré** |
| `languages` | array (`fr`, `ee`, `gej`, `kbp`, `en`…) |
| `locality` → Locality | niveau quartier ou commune |
| `location` | Point nullable |
| `location_source` | `user_pin`, `device_gps`, `locality_centroid`, `none` |
| `location_precision` | `exact`, `approximate` (affichage public) |
| `service_radius_km` | zone d'intervention |
| `service_localities` | M2M Locality (zones desservies explicitement) |
| `price_min_xof`, `price_max_xof`, `price_unit` | **indicatifs, déclarés** ; `price_unit` : `prestation`, `heure`, `jour`, `piece` |
| `availability_status` | `available`, `busy`, `hidden` |
| `available_for_missions` | bool |
| `available_now_until` | timestamptz nullable (disponibilité immédiate) |
| `working_hours` | JSONB (jours/horaires) |
| `completion_score` | 0–100, recalculé par service |
| `rating_avg`, `rating_count` | dénormalisés, recalculés à chaque avis publié |
| `search_vector` | tsvector, index GIN |
| `is_published` | publié dès que les champs minimaux sont remplis |
| `is_demo` | |
| Index | GiST `location`, GIN `search_vector`, (`primary_profession`, `availability_status`), `locality` |

### `ProfileProfession`
`profile`, `profession`, `specialties` (M2M Specialty), `is_primary`. Unique (`profile`, `profession`).

### `UserSkill` (base du **carnet de compétences**, rattaché à l'utilisateur, pas au profil pro)

| Champ | Notes |
|---|---|
| `user`, `skill` | unique ensemble |
| `level` | `beginner`, `intermediate`, `advanced`, `expert` (déclaré) |
| `status` | `declared` → `documented` (preuve jointe) → `validated` (par personne habilitée) |
| `evidence_portfolio_items` | M2M PortfolioItem |
| `is_public` | affichage sur le profil |

### `SkillValidation`
`user_skill`, `validator` → User, `context_type` (`enrollment`, `organization`, `verification`), `enrollment` → Enrollment (nullable), `organization` → Organization (nullable), `level_validated`, `comment`, `validated_at`, `revoked_at`. Une validation n'est possible que si le validateur a une relation vérifiable avec l'apprenant (formateur de son inscription, membre `trainer` de l'organisation).

## 6. Portfolio — `portfolios`

### `PortfolioItem`
`id` (UUID), `profile` → ProfessionalProfile, `title`, `description`, `profession` → Profession (nullable), `specialty` → Specialty (nullable), `completed_on` (date, facultatif), `order` (int), `is_published`, `is_demo`. Index (`profile`, `order`).

### `PortfolioMedia`
`id`, `item` → PortfolioItem, `kind` (`image`, `video`), `original_key`, `variants` (JSONB `{ "320": key, "800": key, "1600": key }`), `processing_status` (`pending`, `ready`, `failed`), `width`, `height`, `size_bytes`, `duration_s`, `order`, `alt_text`.

Limite du nombre de réalisations / médias via `entitlements` (freemium) — valeurs en paramètres.

## 7. Organisations — `organizations`

### `Organization`
| Champ | Notes |
|---|---|
| `id`, `slug` | |
| `type` | `training_center`, `company`, `association`, `cooperative`, `public_body` |
| `name`, `description`, `logo` | |
| `legal_identifier` | n° RCCM / NIF / agrément (privé, vérifiable) |
| `phone`, `email`, `website` | |
| `locality`, `address`, `location`, `location_source` | |
| `can_train`, `can_recruit` | capacités (un centre peut aussi recruter) |
| `status` | `active`, `suspended`, `archived` |
| `is_demo` | |

### `OrganizationMember`
`organization`, `user`, `role` (`owner`, `admin`, `recruiter`, `trainer`, `member`), `status` (`active`, `revoked`), `invited_by`, `joined_at`, `revoked_at`. Unique (`organization`, `user`). Règle : au moins un `owner` actif.

### `OrganizationInvitation`
`organization`, `phone_number`, `role`, `token_hash`, `expires_at`, `accepted_at`, `invited_by`.

## 8. Demandes et devis — `services`, `quotes`

### `ServiceRequest`
| Champ | Notes |
|---|---|
| `id` | UUID |
| `client` → User | |
| `title`, `description` | |
| `category` → Category, `profession` → Profession (nullable) | |
| `locality` → Locality, `location` (nullable), `address_hint` | adresse précise visible seulement par le pro retenu |
| `budget_min_xof`, `budget_max_xof` | indicatifs, nullables |
| `desired_date`, `is_flexible_date` | |
| `visibility` | `public` (pros correspondants), `targeted` (pros invités) |
| `invited_professionals` | M2M ProfessionalProfile |
| `status` | `draft`, `published`, `quotes_received`, `in_discussion`, `accepted`, `in_progress`, `completed`, `cancelled`, `expired` |
| `accepted_quote` → Quote | nullable, unique |
| `published_at`, `expires_at`, `completed_at`, `cancelled_at` | |
| `cancel_reason` | |
| `is_demo` | |
| Index | (`status`, `category`, `locality`), GiST `location` |

### `ServiceRequestPhoto`
`request`, `original_key`, `variants`, `order`.

### `ServiceRequestStatusHistory` — hérite `StatusHistoryBase`.

### `Quote`
| Champ | Notes |
|---|---|
| `id` | UUID |
| `service_request` → ServiceRequest | |
| `professional` → ProfessionalProfile | |
| `description`, `price_xof`, `delay_days`, `conditions`, `message` | |
| `valid_until` | nullable |
| `status` | `submitted`, `revised`, `withdrawn`, `accepted`, `rejected`, `not_selected`, `expired` |
| `revision` | int ; une révision crée une nouvelle version (`QuoteRevision`) pour garder l'historique |
| Contrainte | unique (`service_request`, `professional`) — un devis actif par pro et par demande |

### `QuoteRevision`
Copie figée des champs financiers à chaque modification (`quote`, `revision`, `price_xof`, `delay_days`, `conditions`, `created_at`).

### `QuoteStatusHistory` — hérite `StatusHistoryBase`.

### Cycle de vie d'une demande

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> published : publier
    published --> quotes_received : 1er devis
    quotes_received --> in_discussion : conversation ouverte
    published --> in_discussion : conversation (demande ciblée)
    quotes_received --> accepted : client accepte un devis
    in_discussion --> accepted : client accepte un devis
    accepted --> in_progress : pro démarre
    in_progress --> completed : client confirme la fin
    draft --> cancelled
    published --> cancelled
    quotes_received --> cancelled
    in_discussion --> cancelled
    accepted --> cancelled : motif obligatoire
    published --> expired : date d'expiration (Celery beat)
    quotes_received --> expired
    completed --> [*]
```

À l'acceptation d'un devis, les autres passent à `not_selected` (D-09) ; le pro retenu reçoit l'adresse précise.

## 9. Formations — `training`

### `Training`
| Champ | Notes |
|---|---|
| `id`, `slug` | |
| `owner_user` → User | formateur indépendant (nullable) |
| `owner_organization` → Organization | centre (nullable) |
| Contrainte | `CHECK` : **exactement un** des deux propriétaires |
| `title`, `description`, `objectives`, `prerequisites`, `conditions` | |
| `profession` → Profession, `skills` M2M Skill (compétences travaillées) | |
| `level` | `beginner`, `intermediate`, `advanced` |
| `format` | `in_person`, `online`, `hybrid`, `apprenticeship` |
| `duration_hours`, `duration_label` | |
| `price_xof` | 0 = gratuit |
| `certification_type` | `none`, `participation_attestation`, `skills_attestation`, `official_certification` |
| `certification_details` | ; `official_certification` exige une organisation **vérifiée** avec référence d'agrément (D-13) |
| `status` | `draft`, `published`, `inactive`, `archived` |
| `trainers` | M2M User (formateurs intervenants) |
| `search_vector` | GIN |

### `TrainingModule`
`training`, `title`, `description`, `order`, `skills` M2M Skill. Représente le **programme**.

### `TrainingSession`
`training`, `start_date`, `end_date`, `schedule` (texte/JSON), `locality`, `address`, `location`, `capacity`, `enrollment_deadline`, `status` (`open`, `full`, `closed`, `cancelled`, `completed`).

### `Enrollment`
| Champ | Notes |
|---|---|
| `session` → TrainingSession, `learner` → User | unique ensemble |
| `motivation` | |
| `status` | `submitted`, `accepted`, `waitlisted`, `rejected`, `withdrawn`, `in_progress`, `completed`, `dropped` |
| `decided_by`, `decided_at`, `decision_note` | |
| `progress_percent` | dénormalisé |
| Règle | acceptation impossible au-delà de `capacity` (verrou transactionnel `select_for_update`) |

### `EnrollmentStatusHistory`, `ModuleProgress` (`enrollment`, `module`, `status`, `completed_at`, `validated_by`), `Attendance` (`enrollment`, `date`, `present`, `recorded_by`).

### `Assessment`
`enrollment`, `skill` (nullable), `module` (nullable), `evaluator` → User, `result` (`not_acquired`, `in_progress`, `acquired`, `mastered`), `score` (nullable), `comment`, `assessed_at`. Un résultat `acquired`/`mastered` peut créer une `SkillValidation` sur le `UserSkill` de l'apprenant.

### `Certificate`
`enrollment` (unique), `type` (copie de `certification_type`), `reference` (unique, vérifiable publiquement), `issued_by` → User, `issued_at`, `pdf_key`, `revoked_at`, `disclaimer` (texte imposé si non officiel : « Attestation délivrée par [émetteur]. Ce document n'est pas un diplôme d'État. »).

## 10. Emploi et missions — `employment`

### `Opportunity` (offres d'emploi **et** missions dans une même table, D-14)

| Champ | Notes |
|---|---|
| `id`, `slug` | |
| `organization` → Organization | publiant (`can_recruit`) |
| `created_by` → User | membre `owner/admin/recruiter` |
| `type` | `cdi`, `cdd`, `internship`, `apprenticeship`, `temporary_mission`, `daily_mission`, `replacement`, `reinforcement` |
| `title`, `description`, `conditions`, `working_hours` | |
| `profession` → Profession, `skills` M2M Skill | |
| `locality`, `location`, `location_source` | |
| `salary_min_xof`, `salary_max_xof`, `salary_period` (`hour`, `day`, `month`, `mission`), `salary_disclosed` | |
| `positions_count` | |
| `start_date`, `duration_days` | surtout pour missions |
| `application_deadline` | |
| `requires_cv`, `requires_portfolio` | |
| `practical_test_policy` | texte affiché si un test est prévu (JOB-07) |
| `status` | `draft`, `published`, `closed`, `filled`, `expired`, `archived` |
| Index | (`status`, `type`, `profession`, `locality`), GiST `location`, GIN `search_vector` |

### `Application`
| Champ | Notes |
|---|---|
| `opportunity`, `applicant` → User | unique ensemble |
| `message`, `cv_key` (privé), `portfolio_items` M2M | |
| `status` | `received`, `under_review`, `shortlisted`, `interview`, `accepted`, `rejected`, `withdrawn` |
| `recruiter_notes` | **jamais visibles par le candidat** |
| Règle | création refusée si l'offre n'est pas `published` ou si la date limite est dépassée (JOB-06) |

### `ApplicationStatusHistory`, `Interview`
`Interview` : `application`, `scheduled_at`, `mode` (`in_person`, `phone`, `video`), `location_text`, `kind` (`interview`, `practical_test`), `test_description`, `status` (`proposed`, `confirmed`, `done`, `cancelled`), `outcome_note`.

## 11. Messagerie — `messaging`

### `Conversation`
`id`, `context_type` (`service_request`, `quote`, `application`, `enrollment`, `direct`, futur `listing`), `context_id` (UUID), `created_by`, `last_message_at`. Index (`context_type`, `context_id`).

### `ConversationParticipant`
`conversation`, `user`, `last_read_at`, `is_archived`, `is_muted`. Unique ensemble.

### `Message`
`id`, `conversation`, `sender`, `kind` (`text`, `system`, futur `image`, `document`, `audio`), `body` (≤ 4000), `edited_at`, `deleted_at` (suppression logique), `created_at`. Index (`conversation`, `created_at`).

### `MessageAttachment` (prévu, désactivé au MVP)
`message`, `kind`, `storage_key`, `content_type`, `size_bytes`, `duration_s`.

### `UserBlock`
`blocker`, `blocked`, `created_at`. Unique ensemble. Un blocage empêche toute nouvelle conversation et tout nouveau message entre les deux.

## 12. Notifications — `notifications`

### `Notification`
`id`, `recipient`, `type` (`quote_received`, `quote_accepted`, `message_received`, `application_status`, `enrollment_status`, `verification_decision`, …), `title`, `body`, `target_url` (chemin frontend relatif), `data` (JSONB), `read_at`, `channels_sent` (array), `created_at`. Index (`recipient`, `read_at`, `created_at`).

### `NotificationPreference`
`user`, `type`, `in_app`, `sms`, `email`. Valeurs par défaut en paramètres.

## 13. Vérification — `verification`

### `VerificationRequest`
| Champ | Notes |
|---|---|
| `id` | UUID |
| `type` | `identity`, `qualification`, `organization` (le téléphone est vérifié par OTP, pas ici) |
| `subject_user` → User / `subject_organization` → Organization | `CHECK` exactement un |
| `qualification_profession` → Profession, `qualification_skill` → Skill | pour `qualification` : **ce qui est vérifié est précis** (VERIF-05) |
| `declared_data` | JSONB (n° de document, intitulé du diplôme, émetteur…) |
| `status` | `submitted`, `in_review`, `needs_more_info`, `approved`, `rejected`, `expired`, `withdrawn` |
| `assigned_to` → User | agent `verifier` |
| `valid_until` | nullable (pièce d'identité expirant) |

### `VerificationDocument`
`request`, `kind` (`id_card_front`, `id_card_back`, `passport`, `diploma`, `certificate`, `rccm`, `other`), `storage_key` (**bucket privé**), `content_type`, `size_bytes`, `checksum_sha256`, `uploaded_at`, `purged_at` (conservation limitée, D-16).

### `VerificationDecision` (ajout seul)
`request`, `agent` → User, `decision` (`approve`, `reject`, `request_info`), `reason` (obligatoire sauf `approve`), `internal_note`, `created_at`.

### Badges affichés
Calculés à partir des demandes `approved` non expirées : « Téléphone vérifié » (OTP), « Identité vérifiée », « Qualification vérifiée : *Couture — CAP* », « Organisation vérifiée ». Jamais de badge global.

Chaque consultation d'un justificatif crée une entrée `AuditLog` (`verification.document.viewed`).

## 14. Avis et signalements — `reviews`

### `Review`
| Champ | Notes |
|---|---|
| `id` | UUID |
| `author` → User | |
| `subject_user` → User / `subject_organization` → Organization | |
| `interaction_type` | `service`, `training`, `employment` |
| `quote` → Quote / `enrollment` → Enrollment / `application` → Application | `CHECK` **exactement un**, cohérent avec `interaction_type` |
| `rating_overall` | 1–5 |
| `rating_quality`, `rating_timeliness`, `rating_communication`, `rating_professionalism`, `rating_value` | 1–5, facultatifs |
| `comment` | ≤ 2000 |
| `status` | `published`, `hidden_pending_review`, `removed` |
| `moderated_by`, `moderation_reason` | |
| Contraintes | unique (`author`, `quote`), (`author`, `enrollment`), (`author`, `application`) ; auteur ≠ sujet |
| Règle | création seulement si l'interaction est terminée (`completed`) et que l'auteur en est partie prenante ; délai maximal (ex. 60 jours) |

### `ReviewResponse`
`review` (unique), `author` (le sujet de l'avis), `body`, `status`.

### `Report` (signalement générique)
`id`, `reporter`, `target_type` (`user`, `profile`, `portfolio_item`, `review`, `message`, `service_request`, `training`, `opportunity`, futur `listing`), `target_id`, `reason` (`fraud`, `harassment`, `inappropriate`, `fake_profile`, `spam`, `illegal`, `other`), `details`, `status` (`open`, `in_review`, `resolved`, `dismissed`), `handled_by`, `resolution_note`, `resolved_at`. Index (`status`, `created_at`), (`target_type`, `target_id`).

Une contestation d'avis = un `Report` de type `review` déposé par le sujet de l'avis.

## 15. Administration — `administration`

### `AuditLog` (ajout seul)
`id`, `actor` → User (nullable pour système), `action` (ex. `role.granted`, `user.suspended`, `verification.approved`, `profession.updated`), `target_type`, `target_id`, `changes` (JSONB avant/après, **sans données sensibles**), `ip_address`, `user_agent`, `created_at`. Index (`action`, `created_at`), (`target_type`, `target_id`). Aucune permission `change`/`delete` dans l'admin ; option de durcissement par `REVOKE UPDATE, DELETE` au niveau base.

### `PlatformSetting` (singleton)
`platform_name`, `tagline`, `logo_key`, `favicon_key`, `color_primary`, `color_accent`, `color_background`, `support_phone`, `support_email`, `support_whatsapp`, `default_language`, `enabled_languages`, `ranking_weights` (JSONB), `feature_flags` (JSONB), `updated_by`.

### `LegalDocument`
`kind` (`terms`, `privacy`, `moderation_policy`), `version`, `content`, `published_at`. Consentement : `UserConsent` (`user`, `document`, `accepted_at`).

### `HelpArticle` (textes d'aide)
`slug`, `title`, `body`, `translations`, `is_published`.

## 16. Préparation freemium (phase 8, structure seulement)

`Plan` (`code`, `name`, `audience` : `individual` / `organization`, `features` JSONB, `price_xof`, `is_active`) et `Subscription` (`plan`, `user` | `organization`, `status`, `starts_at`, `ends_at`). Au MVP : un seul plan `free` en données de configuration, aucune table de paiement.

## 17. Marketplace (phase 8, esquisse)

`Listing` (`owner_user` | `owner_organization`, `kind` : `sale`, `rental`, `wanted`, `exchange`, `category`, `title`, `description`, `condition`, `price_xof`, `rental_period`, `locality`, `location`, `status`, `is_regulated`), `ListingPhoto`. Réutilise `Report`, `Conversation` (`context_type=listing`).

## 18. Index et performances — synthèse

| Requête critique | Index |
|---|---|
| Recherche pro texte | GIN `profiles_professionalprofile.search_vector` + GIN trigram sur `professions_profession.name` |
| Recherche par distance | GiST `location` (geography) sur profils, demandes, offres, sessions |
| Filtre localité | B-tree sur `locality_id` + ancêtres dénormalisés |
| Liste notifications non lues | (`recipient_id`, `read_at`) partiel `WHERE read_at IS NULL` |
| Messages d'une conversation | (`conversation_id`, `created_at`) |
| Demandes visibles par un pro | (`status`, `profession_id`, `locality_id`) |

## 19. Extensions PostgreSQL requises

`postgis`, `pg_trgm`, `unaccent` — créées par migration (`CreateExtension`) en phase 1.
