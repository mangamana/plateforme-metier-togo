# Profils (professionnel, formateur, organisation)

> Phase 3 — état réel du code : `backend/apps/profiles`, `backend/apps/organizations`, `frontend/src/modules/professional`, `frontend/src/modules/organizations`.

## 1. Compte ≠ profil

Le **compte** (`accounts.User`) porte l'identité, le numéro de connexion et les rôles. Les **profils** ne dupliquent rien de cela : ils ne contiennent que ce qui concerne l'activité.

| Profil | Modèle | Rôle requis | Cardinalité |
|---|---|---|---|
| Professionnel / artisan | `ProfessionalProfile` | `PROFESSIONAL` | 0 ou 1 par compte |
| Formateur indépendant | `TrainerProfile` | `TRAINER` | 0 ou 1 par compte (lié au profil professionnel s'il existe) |
| Organisation | `OrganizationProfile` | voir § 5 | 1 par propriétaire en phase 3 |

Le « profil client » et le « profil apprenant » n'ont pas encore de données propres : ils correspondent aux rôles `CLIENT` et `LEARNER` du compte (leurs données arriveront avec les demandes de service et les formations).

## 2. Profil professionnel

### Contenu

| Groupe | Champs |
|---|---|
| Présentation | `professional_title`, `short_description` (200 car.), `biography` (3 000 car.), `years_of_experience` (déclaré), `profile_photo` (+ miniature), `cover_photo` |
| Métier | `main_profession`, `other_professions`, `specialties` (doivent appartenir aux métiers déclarés) |
| Coordonnées **publiques facultatives** | `phone_number_public`, `email_public`, `website` — distinctes des coordonnées privées du compte |
| Localisation | `region`, `prefecture`, `commune`, `quarter` (hiérarchie vérifiée), `locality_details` (saisie libre), `address_details` (**privée**), `latitude`/`longitude` (**privées**), `public_location_precision`, `can_travel`, `accepts_remote_work` |
| Zones d'intervention | `ServiceArea` (plusieurs localités, rayon facultatif) |
| Disponibilité | `availability_status` (Disponible, Occupé, Indisponible, Sur rendez-vous), `is_available`, `availability_message`, `availability_updated_at` |
| Tarifs indicatifs | `pricing_mode` (horaire, journalier, forfait, sur devis), `indicative_min_price`, `indicative_max_price` (min ≤ max, contrainte en base), `currency` = XOF — **jamais obligatoires, aucun paiement** |
| Parcours | `ProfessionalSkill`, `ProfessionalExperience`, `ProfessionalQualification`, `ProfileLanguage` |
| État | `visibility_status` (Brouillon, Publié, Suspendu, Archivé), `profile_completion_percentage`, `published_at`, `suspension_reason`, `slug` |

### Adresse publique (slug)

Générée une seule fois à la création depuis le nom (« ama-mensah », puis « ama-mensah-2 »…), jamais modifiée ensuite (pas de lien cassé). Les mots réservés (`me`…) sont exclus. Page : `/professionnels/{slug}`.

### Publication

| Statut | Qui le fixe | Effet |
|---|---|---|
| `DRAFT` | création, « Retirer de la publication » | Invisible du public ; prévisualisable par le titulaire |
| `PUBLISHED` | le titulaire, si les conditions sont remplies | Visible publiquement |
| `SUSPENDED` | l'administration (action journalisée) | Invisible ; le titulaire ne peut ni publier ni dépublier |
| `ARCHIVED` | réservé (non utilisé en phase 3) | — |

Conditions de publication (`services.publication_requirements`) : rôle `PROFESSIONAL` actif, **téléphone vérifié**, intitulé, description courte, métier principal, région.
Le profil public n'est servi que si : statut `PUBLISHED` **et** compte actif **et** rôle `PROFESSIONAL` actif (sinon 404).

### Complétion (transparente)

Calcul unique dans `apps/profiles/completion.py`, recalculé après chaque modification, détail renvoyé par l'API (`completion.criteria`).

| Critère | Poids |
|---|---|
| Intitulé professionnel et description courte | 10 |
| Présentation détaillée (≥ 50 caractères) | 10 |
| Photo de profil | 10 |
| Métier principal | 15 |
| Au moins une compétence | 15 |
| Au moins une expérience **ou** qualification | 10 |
| Au moins une langue | 5 |
| Localisation (au moins la région) | 10 |
| Disponibilité renseignée (au moins une fois) | 5 |
| Au moins une réalisation **publique** | 10 |
| **Total** | **100** |

Les tarifs et coordonnées publiques ne comptent pas (facultatifs par nature). La complétion mesure le **remplissage**, jamais la **vérification** : une qualification déclarée compte, qu'elle soit vérifiée ou non.

### Vérifications affichées

Uniquement ce qui a réellement été vérifié : « Téléphone vérifié » (code SMS, phase 2) et le statut de chaque qualification (« Déclarée (non vérifiée) » par défaut ; « Vérifiée » seulement après une action de l'administration, journalisée). Aucun badge global « profil certifié ». Créer un profil ou joindre un document ne vérifie rien.

### Données jamais publiques

Adresse précise, coordonnées GPS, numéro et e-mail du compte, justificatifs, réalisations privées, localisation plus précise que le niveau choisi. Testé (`test_public_profile_never_exposes_private_data`) et vérifié dans le navigateur.

## 3. Profil formateur

`TrainerProfile` : présentation, domaines (métiers du référentiel), expérience pédagogique, années d'enseignement, formats (présentiel / en ligne / hybride), disponibilité, langues, tarif indicatif. Lien automatique vers le profil professionnel s'il existe. Pas encore de page publique : elle viendra avec le catalogue de formations (phase 5).

## 4. Signalements

`POST /profiles/{slug}/report/` (connecté, 10/jour) : motif (faux profil, arnaque, contenu inapproprié, autre) + précisions. Un seul signalement ouvert par personne et par profil ; impossible de signaler son propre profil. Traitement dans l'administration : « traité », « classé sans suite », ou « suspendre les profils signalés » (journalisé).

## 5. Organisations

`OrganizationProfile` : nom, type (centre de formation, entreprise, atelier, association, coopérative, autre), description, logo, couverture, coordonnées publiques, adresse, localisation, n° d'immatriculation (**déclaratif**), statut de vérification (modifiable **uniquement** par l'administration, journalisé).

Règles de création : téléphone vérifié ; au moins un des rôles `PROFESSIONAL`, `TRAINER`, `TRAINING_CENTER`, `RECRUITER` ; le type « Centre de formation » exige le rôle `TRAINING_CENTER` (soumis à validation). Une organisation par propriétaire en phase 3 ; le modèle (`owner` + futur `OrganizationMember`) permet d'ajouter des membres sans le modifier. Pas encore de page publique d'organisation.

## 6. API

| Méthode | Route | Description |
|---|---|---|
| POST | `/profiles/` | Créer mon profil (rôle PROFESSIONAL) |
| GET / PATCH | `/profiles/me/` | Mon profil (complétion, conditions de publication, compteurs) / enregistrement progressif |
| POST | `/profiles/me/publish/`, `/profiles/me/unpublish/` | Publication |
| GET | `/profiles/me/preview/` | Aperçu public de mon profil (même brouillon) |
| POST / DELETE | `/profiles/me/photos/`, `/profiles/me/photos/{profile\|cover}/` | Photos (multipart : `kind`, `file`) |
| PATCH | `/profiles/me/availability/` | Disponibilité |
| GET POST / PATCH DELETE | `/profiles/me/skills/`, `.../{id}/` | Compétences |
| idem | `/profiles/me/experiences/`, `/profiles/me/qualifications/`, `/profiles/me/languages/`, `/profiles/me/service-areas/` | Parcours, langues, zones |
| POST / DELETE | `/profiles/me/qualifications/{id}/document/` | Justificatif privé |
| GET | `/profiles/qualifications/{id}/document/` | Téléchargement : titulaire ou administrateur (audit) |
| GET | `/profiles/{slug}/` | Profil public |
| POST | `/profiles/{slug}/report/` | Signaler |
| GET / POST / PATCH | `/trainer-profiles/me/` | Profil formateur (rôle TRAINER) |
| POST | `/organizations/` | Créer mon organisation |
| GET / PATCH | `/organizations/me/` | Mon organisation |
| POST | `/organizations/me/images/` | Logo / couverture |

Toutes les routes `me` ne portent que sur le profil de l'utilisateur connecté : un élément appartenant à quelqu'un d'autre renvoie **404**. Elles exigent le rôle correspondant (403 sinon).

## 7. Interfaces

| Route | Contenu |
|---|---|
| `/espace-professionnel` | Photo, nom, métier, localisation, statut, complétion avec critères manquants, compteurs réels, disponibilité rapide, raccourcis |
| `/espace-professionnel/profil?etape=1…8` | Éditeur en 8 étapes, chacune enregistrée séparément (brouillon serveur) |
| `/espace-professionnel/portfolio` | Voir `portfolio.md` |
| `/espace-professionnel/competences` | Recherche, ajout, niveau, années, principale, suppression |
| `/professionnels/{slug}` | Profil public (+ signalement pour les utilisateurs connectés) |
| `/espace-formateur/profil` | Profil formateur |
| `/mon-organisation` | Création / modification, logo, couverture |
