# Référentiel des métiers, compétences et langues

> Phase 3 — `backend/apps/professions`, `Language` dans `backend/apps/profiles`.

## 1. Principe

Aucun métier, compétence ou langue n'est codé dans le frontend : tout vient de l'API, et l'administration ajoute, renomme, réordonne ou **désactive** les éléments depuis `/admin/` sans modifier le code. Un élément utilisé n'est jamais supprimé (clés `PROTECT`) : on le désactive, il disparaît alors des listes publiques.

## 2. Modèles

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `ProfessionCategory` | nom, slug, description, icône (nom Lucide), ordre, actif | slug unique |
| `Profession` | catégorie, nom, slug, description, `synonyms` (recherche), ordre, actif | slug unique |
| `ProfessionSpecialty` | métier, nom, slug, actif | unique par métier |
| `Skill` | nom, `normalized_name`, description, métiers (M2M), statut (`VALIDATED` / `PENDING`), créée par, active | `normalized_name` **unique** |
| `ProfessionSuggestion` | utilisateur, nom proposé, catégorie, description, statut, réponse, métier créé | — |
| `Language` | nom, code ISO 639, ordre, active | nom unique |

## 3. Données initiales (migration `professions.0002`, `profiles.0002`)

Base de départ **administrable**, pas une nomenclature officielle (source : `apps/professions/seed_data.py`) :
- les **18 catégories** du cahier des charges, dans l'ordre demandé ;
- **56 métiers**, dont tous les exemples demandés (formes féminines regroupées : « Coiffeur / Coiffeuse ») et quelques métiers pour les catégories sans exemple (électricien bâtiment, installateur solaire, plombier, frigoriste, chauffeur, conducteur de taxi-moto, aide à domicile, photographe…). « Autres métiers » reste vide ;
- **96 spécialités** et **87 compétences** courantes ;
- **7 langues** : Français (fr), Anglais (en), Éwé (ee), Mina/gen (gej), Kabiyè (kbp), Tem/kotokoli (kdh), Hausa (ha).

Toute évolution ultérieure de ces données doit passer par une **nouvelle** migration de données (les migrations déjà appliquées ne sont pas rejouées).

## 4. Compétences sans doublon

1. Le nom est **normalisé** (minuscules, sans accents, espaces uniques) : « Soudure  À l'Arc » = « soudure a l'arc ». Ce nom normalisé est unique en base.
2. L'autocomplétion (`GET /skills/?q=`) combine recherche sans accents et **similarité trigramme** (`pg_trgm`) : une faute de frappe (« maconerie ») retrouve « Maçonnerie ».
3. Si le professionnel saisit une compétence absente, elle est créée avec le statut **PENDING** (« proposée, à examiner ») : visible sur son profil, invisible dans l'autocomplétion des autres jusqu'à validation (action « Valider les compétences proposées » dans l'admin).
4. Les niveaux (Débutant, Intermédiaire, Avancé, Expert) sont **déclaratifs** ; l'interface et le profil public le précisent.

## 5. Métier manquant

`POST /professions/suggestions/` (connecté, 10/jour) : nom, catégorie, précisions. Refusé si le métier existe déjà. Dans l'admin : action « Accepter » (crée le métier dans la catégorie choisie, journalisé) ou « Refuser ».

## 6. API (publique, sans authentification)

| Route | Paramètres |
|---|---|
| `GET /professions/categories/` | — (avec `profession_count`) |
| `GET /professions/` | `category`, `q` (nom et synonymes, sans accents) |
| `GET /professions/{id}/` | — (avec spécialités et compétences validées) |
| `GET /professions/{id}/specialties/` | — |
| `GET /skills/` | `q` (≥ 2 car., 20 résultats max), `profession` |
| `GET /languages/` | — |
| `POST /professions/suggestions/` | connecté |

Les catégories sont triées explicitement (`display_order`, `name`) : Django n'applique pas `Meta.ordering` aux requêtes avec agrégat (anomalie détectée par les tests).
