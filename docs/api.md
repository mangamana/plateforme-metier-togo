# API REST — `/api/v1/`

> Statut : **proposition phase 0**. Ce document fixe les conventions et la carte des routes. Le contrat détaillé (schémas, exemples) sera généré par **drf-spectacular** (`/api/v1/schema/`, interface `/api/v1/docs/` en développement uniquement) et les types TypeScript du frontend en seront dérivés.

## 1. Conventions

| Sujet | Règle |
|---|---|
| Préfixe | `/api/v1/` ; une rupture de contrat ⇒ `/api/v2/` |
| Format | JSON UTF-8 ; champs en `snake_case` |
| Identifiants | UUID pour les ressources utilisateur ; `slug` pour profils publics et référentiels |
| Authentification | `Authorization: Bearer <access>` ; refresh via cookie httpOnly |
| Langue | En-tête `Accept-Language` (`fr` par défaut) pour messages et référentiels |
| Pagination | Curseur pour flux (messages, notifications) ; numérotée pour listes de recherche : `?page=2&page_size=20` (max 50) |
| Réponse paginée | `{ "count", "next", "previous", "results": [...] }` |
| Filtres | Paramètres de requête (`?profession=couture&region=maritime&available=true`) |
| Tri | `?ordering=-rating,distance` ; valeurs autorisées documentées par endpoint |
| Dates | ISO 8601 UTC (`2026-10-30T14:00:00Z`) ; dates seules `YYYY-MM-DD` |
| Montants | Entiers FCFA, champs suffixés `_xof` |
| Téléphones | E.164 en sortie ; l'entrée locale à 8 chiffres est normalisée |
| Transitions d'état | Actions explicites `POST /ressource/{id}/<action>/` (pas de `PATCH status`) |
| Idempotence | En-tête `Idempotency-Key` accepté sur les créations sensibles (demande, devis, candidature) pour les réseaux instables |

### Format d'erreur unique

```json
{
  "code": "validation_error",
  "message": "Certains champs sont invalides.",
  "fields": { "phone_number": ["Numéro de téléphone invalide."] }
}
```

| HTTP | `code` |
|---|---|
| 400 | `validation_error`, `invalid_transition` |
| 401 | `not_authenticated`, `token_expired` |
| 403 | `permission_denied`, `account_suspended`, `phone_not_verified` |
| 404 | `not_found` (aussi pour les objets existants mais non autorisés) |
| 409 | `conflict` (ex. devis déjà déposé, capacité atteinte) |
| 413 | `file_too_large` |
| 415 | `unsupported_file_type` |
| 429 | `rate_limited` (+ en-tête `Retry-After`) |
| 500 | `server_error` (aucun détail technique) |

### Limitation de débit (valeurs initiales, ajustables)

| Portée | Limite |
|---|---|
| `auth_login` | 5 / min / IP et 10 / h / numéro |
| `otp_send` | 3 / 15 min et 10 / 24 h / numéro ; 20 / h / IP |
| `otp_verify` | 5 essais / code |
| `register` | 10 / h / IP |
| `conversation_create` | 20 / jour / utilisateur |
| `report_create` | 20 / jour / utilisateur |
| Anonyme global | 60 / min / IP |
| Authentifié global | 240 / min / utilisateur |

Légende des accès : **P** public · **A** authentifié · **R(x)** rôle `x` · **O** propriétaire · **M(x)** membre d'organisation avec rôle `x` · **S(x)** rôle staff `x`.

## 2. Plateforme

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/platform/config/` | P | Nom, logo, couleurs, contacts, langues, drapeaux de fonctionnalités |
| GET | `/platform/legal/{kind}/` | P | CGU, confidentialité, politique de modération |
| GET | `/health/` | P | État (base, Redis) — réponse minimale |

## 3. Authentification — `accounts` *(implémenté en phase 2)*

Les routes réellement disponibles, leurs accès, limites et codes d'erreur sont documentés dans
[`authentication.md`](authentication.md) § 7 et [`roles-and-permissions.md`](roles-and-permissions.md) § 5.
Écarts avec le plan initial ci-dessous : `me/` est sous `/auth/` (`/auth/me/`), les rôles sous `/auth/roles/`,
`/auth/my-roles/`, `/auth/role-requests/` et `/auth/users/{id}/roles/` ; le changement de numéro et les préférences
(`/me/preferences/`) ne sont pas encore implémentés. La documentation interactive (`/api/v1/docs/`) fait foi.

## 4. Référentiels — `locations`, `professions`

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/localities/` | P | `?level=region&parent=<id>&q=` |
| GET | `/localities/{id}/` | P | Avec ancêtres |
| GET | `/categories/` | P | Catégories actives, avec nombre de métiers |
| GET | `/professions/` | P | `?category=&q=` |
| GET | `/professions/{slug}/` | P | Avec spécialités et compétences |
| GET | `/skills/` | P | `?profession=&q=` |

Écritures sur les référentiels : `/admin/...` (§ 13).

## 5. Profils et portfolio — `profiles`, `portfolios`

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/profiles/{slug}/` | P | Profil public (champs privés exclus, badges de vérification précis) |
| GET | `/profiles/{slug}/portfolio/` | P | Réalisations publiées |
| GET | `/profiles/{slug}/reviews/` | P | Avis publiés, séparés par `interaction_type` |
| POST | `/profiles/{slug}/contact/` | A | Révèle les contacts autorisés (journalisé, limité) — selon D-07 |
| GET / PATCH | `/profiles/me/` | R(professional) | Profil pro du propriétaire, avec `completion` détaillée |
| PUT | `/profiles/me/professions/` | R(professional) | Métiers et spécialités |
| PATCH | `/profiles/me/availability/` | R(professional) | Statut, disponibilité immédiate |
| PUT | `/profiles/me/location/` | R(professional) | Point posé + source + précision |
| GET / POST | `/me/skills/` | A | Carnet : compétences déclarées |
| PATCH / DELETE | `/me/skills/{id}/` | O | (une compétence validée ne peut pas être supprimée, seulement masquée) |
| GET | `/me/skills/{id}/validations/` | O | Historique des validations |
| GET / POST | `/portfolio/` | R(professional) | Mes réalisations |
| GET / PATCH / DELETE | `/portfolio/{id}/` | O | |
| POST | `/portfolio/reorder/` | O | `{ "ids": [...] }` |
| POST | `/portfolio/{id}/media/` | O | Téléversement (multipart) |
| DELETE | `/portfolio/{id}/media/{media_id}/` | O | |

## 6. Recherche

| Méthode | Route | Accès | Paramètres |
|---|---|---|---|
| GET | `/search/professionals/` | P | `q, category, profession, specialty, skills, region, prefecture, commune, quarter, lat, lng, radius_km, available, available_now, price_max, rating_min, verified (identity\|qualification), ordering (relevance\|distance\|rating\|-updated), page` |
| GET | `/search/professionals/map/` | P | Mêmes filtres + `bbox` ; renvoie des points allégés (id, slug, nom, métier, point à la précision publique) |
| GET | `/search/trainings/` | P | `q, profession, level, format, locality, price_max, free, starts_after, has_seats` |
| GET | `/search/opportunities/` | P | `q, type, profession, locality, lat, lng, radius_km, missions_only, salary_min` |

La réponse de recherche inclut `applied_ordering` et, par résultat, `distance_km` (si calculable) et `match_reasons` (ex. `["profession", "available_now", "identity_verified"]`) pour un classement explicable.

## 7. Demandes de services — `services` *(livré en phase 4)*

Accès : A = authentifié, C = rôle client, P = rôle professionnel, O = propriétaire. Les listes sont paginées (`?page=`, `?page_size=` ≤ 50).

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/service-requests/` | C | Mes demandes (`?status=`) |
| POST | `/service-requests/` | C | Crée un brouillon |
| GET | `/service-requests/available/` | P | Demandes publiées : `q, category, profession, specialty, region, budget_min, budget_max, urgency, matching, ordering` (recent, urgency, desired_date, budget) ; jamais de donnée privée du client |
| GET | `/service-requests/{id}/` | O ou professionnel concerné | Vue adaptée au lecteur ; adresse précise seulement pour le prestataire retenu |
| PATCH / DELETE | `/service-requests/{id}/` | O | Modification tant que brouillon/publiée ; suppression des brouillons seulement |
| POST | `/service-requests/{id}/publish/` | O, téléphone vérifié | Notifie les professionnels correspondants |
| POST | `/service-requests/{id}/cancel/` | O | `{ reason }` |
| POST | `/service-requests/{id}/start/` | prestataire retenu | → `IN_PROGRESS` |
| POST | `/service-requests/{id}/complete/` | O | → `COMPLETED`, ouvre l'avis |
| GET | `/service-requests/{id}/events/` | O, prestataire retenu | Historique |
| POST | `/service-requests/{id}/attachments/` | O | Photo ou PDF (privé) |
| DELETE | `/service-requests/{id}/attachments/{aid}/` | O | |
| GET | `/service-requests/{id}/attachments/{aid}/download/` | O, professionnel concerné | Téléchargement authentifié |

## 8. Propositions — `quotes` *(livré en phase 4)*

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/proposals/` | A | `?scope=sent` (professionnel) ou `received` (client), `request`, `status` |
| POST | `/proposals/` | P (profil publié, téléphone vérifié) | `{ request, description, amount, delay_days, available_from, conditions, valid_until }` ; 409 si une proposition active existe ou si la précédente a été refusée |
| GET | `/proposals/{id}/` | client ou auteur | Inclut `allowed_actions`, `conversation_id` et le résumé du professionnel (réputation, réalisations) |
| PATCH | `/proposals/{id}/` | auteur, en attente | |
| POST | `/proposals/{id}/accept/` | client | Transaction : une seule acceptée, les autres refusées |
| POST | `/proposals/{id}/reject/` | client | `{ note }` |
| POST | `/proposals/{id}/withdraw/` | auteur | |
| GET / POST / DELETE | `/proposals/{id}/attachment/` | client ou auteur / auteur | Pièce jointe privée |

## 9. Messagerie — `messaging` *(livré en phase 4, REST + interrogation régulière)*

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/conversations/` | A | Mes conversations, compteur `unread_count` |
| POST | `/conversations/` | A | `{ request, proposal? }` ; renvoie l'existante (200) ou crée (201) |
| GET | `/conversations/{id}/` | participant | 404 pour tout autre utilisateur |
| GET | `/conversations/{id}/messages/` | participant | `after`, `before` (ISO 8601), `limit` ≤ 100 → `{ results, has_more }` |
| POST | `/conversations/{id}/messages/` | participant, non bloqué | JSON `{ body }` ou multipart `body` + `files` |
| POST | `/conversations/{id}/read/` | participant | |
| POST | `/conversations/{id}/report/` | participant | `{ reason, details }` |
| GET | `/messages/unread-count/` | A | |
| GET | `/messages/attachments/{id}/` | participant | Téléchargement authentifié |
| GET / POST | `/blocks/` | A | Mes blocages / bloquer `{ user }` |
| DELETE | `/blocks/{user_id}/` | A | Débloquer |

Le WebSocket n'est pas livré (voir `docs/phase-4.md`).

## 10. Notifications — `notifications` *(livré en phase 4)*

| Méthode | Route | Accès |
|---|---|---|
| GET | `/notifications/` | A (`?unread=true`) |
| GET | `/notifications/unread-count/` | A |
| POST | `/notifications/{id}/read/` | O |
| POST | `/notifications/read-all/` | A |
| GET / PUT | `/notifications/preferences/` | A (canaux réellement disponibles + préférences par type ; activer un canal indisponible → 400) |

## 11. Avis — `reviews` *(livré en phase 4)*

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/reviews/` | A | `?scope=received` (professionnel) ou `given` |
| POST | `/reviews/` | client de la prestation **terminée** | `{ request, rating_overall, rating_quality, rating_timeliness, rating_communication, rating_professionalism, comment? }` ; 409 si déjà évalué, 403 sur sa propre activité |
| GET | `/reviews/{id}/` | P si publié, auteur | |
| POST | `/reviews/{id}/reply/` | professionnel évalué | Une seule réponse |
| POST | `/reviews/{id}/report/` | A (pas l'auteur) | `{ reason, details }` |
| GET | `/profiles/{slug}/reviews/` | public | Avis publiés + `summary` (moyenne, nombre, critères, prestations) ; `?ordering=recent|best|worst` |

## 12. Organisations, formations, emploi

### Organisations — `organizations`

| Méthode | Route | Accès |
|---|---|---|
| POST | `/organizations/` | A + téléphone vérifié + rôle adapté (devient propriétaire) |
| GET / PATCH | `/organizations/me/` | propriétaire |
| POST | `/organizations/me/images/` | propriétaire (`kind` = logo ou cover) |

La gestion des membres d'un **centre de formation** est décrite ci-dessous (`/training-centers/me/trainers/`).

### Formations — `training` *(livré en phase 5)*

Accès : P = public, A = authentifié, L = apprenant (rôle `LEARNER`), F = formateur (rôle `TRAINER` ou `TRAINING_CENTER`),
G = gestionnaire de la formation (créateur, propriétaire du centre ou formateur responsable). Une formation, une
candidature ou un module hors de votre périmètre répond **404** (aucune fuite d'existence).

**Catalogue et gestion**

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/trainings/` | P | Catalogue (publiées et complètes) : `q, category, profession, skill, level, training_type, modality, region, commune, free, price_min, price_max, start_after, start_before, organization, trainer, ordering` (relevance, start, recent, price_asc, price_desc) ; paginé (`page`, `page_size` ≤ 50) |
| POST | `/trainings/` | F + téléphone vérifié | Crée un brouillon ; `as_center=true` pour publier au nom de son centre |
| GET | `/trainings/categories/` | P | Catégories (référentiel administrable) avec nombre de formations ouvertes |
| GET | `/trainings/mine/` , `/trainings/mine/stats/` | F | Mes formations / statistiques (publiées, inscriptions, en attente, acceptés, terminées) |
| GET | `/trainings/{id}/` | P (publiée) ou G | Vue publique, ou vue de gestion (actions autorisées, erreurs de publication) |
| PATCH / DELETE | `/trainings/{id}/` | G (édition) | Modification selon le statut ; suppression des brouillons sans candidature |
| POST | `/trainings/{id}/publish/` , `suspend/` , `archive/` , `cancel/` | créateur ou centre | Cycle de vie ; `publish` liste précisément les champs manquants (400) |
| POST | `/trainings/{id}/start/` , `complete/` | G | Démarre (clôt les candidatures non acceptées) / termine |
| POST | `/trainings/{id}/image/` , GET | créateur | Image de présentation (`kind=gallery` pour la galerie), ré-encodée en WebP ; `DELETE /trainings/{id}/images/{image_id}/` |
| POST | `/trainings/{id}/report/` | A | Signalement d'une formation |

**Candidatures**

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `/trainings/{id}/applications/` | L + téléphone vérifié | Postuler : refus si doublon (409), formation complète/annulée/non ouverte, date limite dépassée, propre formation |
| GET | `/trainings/{id}/applications/` | G | Candidatures (`?status=`) ; le téléphone de l'apprenant n'apparaît qu'après acceptation |
| GET | `/training-applications/` | A | Mes candidatures |
| GET | `/training-applications/{id}/` | apprenant ou G | |
| POST | `/training-applications/{id}/review/` , `accept/` , `reject/` , `waitlist/` | G | `{ note }` ; `accept` refusé (409) si toutes les places sont prises |
| POST | `/training-applications/{id}/cancel/` | apprenant | Libère la place ; il peut postuler de nouveau |
| PATCH | `/training-applications/{id}/remarks/` | G | Remarques pédagogiques (visibles par l'apprenant) |
| POST | `/training-applications/{id}/complete/` | G | Valide la fin de formation et les compétences : `{ skills: [{ skill, level }] }` (parmi les compétences enseignées) |

**Suivi pédagogique**

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET / POST | `/trainings/{id}/modules/` | lecture : G ou apprenant accepté (modules disponibles) ; écriture : G | |
| POST | `/trainings/{id}/modules/reorder/` | G | `{ ids: [...] }` (liste complète) |
| PATCH / DELETE | `/training-modules/{id}/` | G | Suppression impossible si déjà suivi |
| POST | `/training-modules/{id}/complete/` | G | Marque le module terminé pour tous les apprenants acceptés |
| GET | `/training-progress/?application={id}` | apprenant ou G | `progress` (`percentage` = null s'il n'y a aucun module), modules, présences |
| POST | `/training-progress/` | G | `{ application, module, completed }` (formation en cours) |
| GET / POST | `/trainings/{id}/sessions/` | lecture : G ou apprenant accepté ; écriture : G | Refusé pour une formation 100 % en ligne |
| GET / POST | `/training-attendance/` | G | `?session=` / `{ session, records: [{ application, status }] }` |

**Compétences, attestations**

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/acquired-skills/` | A | Mes compétences acquises |
| PATCH | `/acquired-skills/{id}/` | titulaire | `{ is_public }` : visible ou non sur le profil public |
| GET | `/training-certificates/` | A | Mes attestations |
| POST | `/training-certificates/` | G | `{ application }` : seulement après validation de la fin de formation ; une par apprenant (409) |
| GET | `/training-certificates/{id}/download/` | titulaire ou G | PDF (`Cache-Control: private, no-store`) |
| GET | `/training-certificates/verify/{code}/` | P | Vérification publique (limitée : 60/heure) ; renvoie aussi la mention « ni diplôme ni certification d'État » |

**Centres et formateurs**

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/training-centers/` , `/training-centers/{slug}/` | P | Centres de formation actifs |
| GET | `/training-centers/me/` | centre | Profil, statistiques, membres |
| POST | `/training-centers/me/trainers/` | centre | `{ phone_number }` : invitation ; réponse identique que le numéro existe ou non |
| DELETE | `/training-centers/me/trainers/{id}/` | centre | Refusé si le formateur anime une formation ouverte |
| GET | `/training-invitations/` | A | Mes invitations |
| POST | `/training-invitations/{id}/accept/` , `decline/` | invité | |
| GET | `/trainers/{id}/` | P | Page publique d'un formateur (jamais de téléphone ni de nom complet) |

Une formation donne lieu à des notifications (types `TRAINING_*`) : candidature reçue, décision, changement de date,
formation qui commence, nouveau module, fin de formation, attestation disponible.

### Emploi et missions — `jobs` *(livré en phase 6)*

Accès : P = public, A = authentifié, R = rôle recruteur (`RECRUITER`), G = gestionnaire de l'offre (créateur ou propriétaire de
l'organisation). Une offre, une candidature ou un entretien hors de votre périmètre répond **404**.
Les routes `/jobs/…` (emploi, stage, apprentissage) et `/missions/…` (mission, journée, occasionnel, prestation) ont la même forme ;
le détail et les actions s'appellent via `/jobs/{id}/…` pour les deux familles.

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/jobs/` , `/missions/` | P | Catalogue (offres publiées dont la date limite n'est pas passée) : `q, category, profession, skill, opportunity_type, work_mode, remote, experience, urgent, region, commune, compensation_min, compensation_max, published_after, organization, ordering` (recent, deadline, start, compensation) ; paginé. L'urgence ne change jamais le classement |
| POST | `/jobs/` | R + téléphone vérifié | Brouillon d'offre d'emploi ; `as_organization=true` pour signer au nom de son organisation |
| POST | `/missions/` | A + téléphone vérifié | Brouillon de mission |
| GET | `/jobs/mine/` , `/jobs/mine/stats/` | A | Mes offres / statistiques (publiées, candidatures, en attente, présélectionnés, acceptés, entretiens à venir, pourvues) |
| GET | `/jobs/{id}/` | P (publiée, pourvue, expirée) ou G | Vue publique (adresse précise masquée) ou vue de gestion |
| PATCH / DELETE | `/jobs/{id}/` | G | Modification selon le statut ; suppression d'un brouillon sans candidature |
| POST | `/jobs/{id}/publish/` , `suspend/` , `resume/` , `fill/` , `cancel/` , `archive/` | G | Cycle de vie ; `publish` liste les champs manquants (400) ; une suspension administrative ne se lève pas côté propriétaire |
| POST / GET | `/jobs/{id}/applications/` | A (postuler : JSON ou multipart `message` + `cv`) / G (liste : `status`, `q`) | 409 si doublon ; refus si offre close, date limite dépassée ou propre offre |
| GET | `/job-applications/` , `/mission-applications/` | A | Mes candidatures de la famille |
| GET | `/job-applications/{id}/` | candidat ou G | La note interne n'est visible que du recruteur |
| POST | `/job-applications/{id}/review/` , `shortlist/` , `accept/` , `reject/` | G | `{ message }` ; `accept` refusé (409) si tous les postes sont pourvus |
| POST | `/job-applications/{id}/withdraw/` | candidat | Annule aussi les entretiens ouverts |
| PATCH | `/job-applications/{id}/note/` | G | Note interne |
| GET | `/job-applications/{id}/cv/` | candidat ou G | CV privé (`Cache-Control: private, no-store`) |
| GET / POST | `/interviews/` | A / G | `?role=candidate|recruiter` ; proposer `{ application, scheduled_at, mode, location_or_link, message }` |
| POST | `/interviews/{id}/respond/` | candidat | `{ action: accept|decline|change, message }` (message obligatoire pour `change`) |
| POST | `/interviews/{id}/cancel/` | G | |
| GET / PUT | `/availability/` | professionnel | Disponibilité (`FROM_DATE` exige `available_from`) |
| GET | `/availability/professionals/` | R | Professionnels publiés : `availability` (liste), `available_by`, `profession`, `skill`, `region`, `q` ; jamais de téléphone ni d'e-mail |
| GET | `/recruiters/{slug}/` | P | Page publique d'une organisation et de ses offres ouvertes |
| POST | `/conversations/` | candidat ou G | `{ job_application }` : messagerie réutilisée |

## 13. Vérification — `verification`

| Méthode | Route | Accès |
|---|---|---|
| GET / POST | `/verifications/` | A — mes demandes (identité, qualification) ou M(owner) pour l'organisation |
| GET | `/verifications/{id}/` | demandeur (sans notes internes) |
| POST | `/verifications/{id}/documents/` | demandeur, si `submitted` ou `needs_more_info` |
| POST | `/verifications/{id}/withdraw/` | demandeur |
| GET | `/staff/verifications/` | S(verifier) — file filtrable, assignation |
| POST | `/staff/verifications/{id}/assign/` | S(verifier) |
| GET | `/staff/verifications/{id}/documents/{doc_id}/` | S(verifier) assigné — URL présignée 5 min, **audit systématique** |
| POST | `/staff/verifications/{id}/decision/` | S(verifier) — `approve` / `reject` (motif) / `request_info` (motif) |

## 14. Administration et modération — `administration`

| Méthode | Route | Accès |
|---|---|---|
| GET / PATCH | `/admin/users/` , `/admin/users/{id}/` | S(admin) |
| POST | `/admin/users/{id}/suspend/` , `/reactivate/` , `/anonymize/` | S(admin) — motif obligatoire, audit |
| POST / DELETE | `/admin/users/{id}/roles/{code}/` | S(admin) — audit |
| CRUD | `/admin/categories/` , `/admin/professions/` , `/admin/specialties/` , `/admin/skills/` , `/admin/localities/` | S(admin) — audit |
| GET / PATCH | `/admin/organizations/` | S(admin) |
| GET / PATCH | `/admin/settings/` | S(admin) |
| CRUD | `/admin/legal-documents/` , `/admin/help-articles/` | S(admin) |
| GET | `/admin/statistics/` | S(admin) — `?from=&to=&region=` |
| GET | `/admin/audit-logs/` | S(admin) — lecture seule |
| GET | `/moderation/reports/` | S(moderator) |
| POST | `/moderation/reports/{id}/resolve/` , `/dismiss/` | S(moderator) |
| POST | `/moderation/reviews/{id}/hide/` , `/restore/` , `/remove/` | S(moderator) — motif |
| POST | `/moderation/content/{type}/{id}/hide/` | S(moderator) |

## 15. Tests de contrat

Pour chaque endpoint, la suite `test_api.py` vérifie au minimum :
1. anonyme → 401 (ou 200 si public) ;
2. mauvais rôle → 403 ;
3. autre utilisateur → 404 sur un objet privé ;
4. propriétaire / rôle autorisé → succès ;
5. champs privés absents des réponses publiques ;
6. transitions interdites → 400 `invalid_transition`.
