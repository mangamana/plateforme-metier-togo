# Phase 9 — Logements, aide à domicile et interface simplifiée

Deux nouveaux modules demandés pour le marché togolais, et une refonte de l'accueil pour les personnes peu à l'aise
avec le numérique.

## 1. Logements (`apps/housing`)

Les bailleurs et propriétaires publient des **maisons, appartements, studios, chambres, boutiques ou terrains**, à
louer ou à vendre. Les clients intéressés **demandent une visite**.

- **Annonce** : brouillon → publiée ⇄ suspendue (modération) → clôturée (louée, vendue ou retirée). Prix indicatif en
  FCFA (loyer mensuel ou prix de vente), caution en mois, chambres, salles d'eau, surface, meublé, eau, électricité,
  région, quartier, date de disponibilité, jusqu'à **8 photos** (nettoyées et redimensionnées par le pipeline d'images
  existant). Un terrain n'a ni chambre ni salle d'eau ; une vente n'a pas de caution (règles aussi en base).
- **Adresse précise privée** : jamais renvoyée au public ni aux autres membres. Un visiteur ne la reçoit qu'une fois sa
  visite **acceptée** ; le propriétaire la voit toujours.
- **Visite** : le client propose un jour et une heure. Règles serveur : au moins 1 h à l'avance, 90 jours au plus,
  entre 7 h et 19 h, pas sur son propre logement, téléphone vérifié, une seule demande active par logement. Le
  propriétaire accepte ou refuse (avec un mot) ; le visiteur peut annuler. **Deux visites acceptées d'un même logement
  ne peuvent pas être à moins de 45 minutes l'une de l'autre**. Fermer une annonce refuse les demandes en attente.
- **Contact** : conversation de messagerie rattachée au logement (une par couple), en plus de la visite.
- **Aucun paiement** : la plateforme met en relation ; l'interface rappelle de ne pas payer avant d'avoir visité et
  signé un accord.
- Signalement, suspension et restauration par l'administration (motif obligatoire, journal d'audit), notifications.

## 2. Aide à domicile (`apps/domestic`)

Annuaire des **personnes ou agences qui proposent des services de domestique** : ménage, cuisine, lessive, garde
d'enfants, soin aux personnes âgées, jardinage, gardiennage, chauffeur, autre.

- **Une fiche par compte** : nom affiché, personne ou agence, services, disponibilité (logé(e), tous les jours, quelques
  jours, ponctuel), expérience, rémunération souhaitée, langues, région, quartier, présentation, **numéro à contacter**
  (normalisé au format international) et « joignable sur WhatsApp ».
- **Le numéro est publié avec consentement explicite** : publier exige `consent: true` (horodaté), et la base refuse
  une fiche publiée sans consentement. Changer de numéro dépublie la fiche (nouveau consentement). Renvoyer le même
  numéro ne change rien.
- **Qui voit le numéro ?** Les **membres connectés dont le téléphone est vérifié**, avec boutons « Appeler »
  (`tel:`) et « WhatsApp » (`wa.me`). Un visiteur anonyme voit la fiche et un numéro masqué (`+228 •• •• 56`) avec
  « Se connecter pour voir le numéro ». La lecture de l'annuaire est limitée en débit (`THROTTLE_DIRECTORY_READ_RATE`)
  pour freiner la collecte automatique.
- **Retrait** : mise en pause à tout moment ; suppression de la fiche = suppression du numéro.
- **Modération** : signalement, suspension/restauration motivées. L'administration **ne voit jamais le numéro** (ni
  affiché, ni cherchable) ; il est exclu de l'interface technique Django.
- **Prudence rappelée à l'écran** : demander des références, rencontrer la personne, ne jamais payer à l'avance. La
  plateforme ne vérifie pas les références.

## 3. Interface simplifiée

- **Accueil** : « Que voulez-vous faire aujourd'hui ? » avec six grosses cases (artisan, travail, formation, maison,
  aide à domicile, matériel) et deux de plus une fois connecté (messages, mon espace). Lien « Besoin d'aide ? ».
- **Lisibilité** : texte de base 18 px, boutons de 48 px minimum, bouton **« Aa »** pour agrandir le texte
  (normal → grand → très grand, mémorisé).
- **Mots simples** : « Se connecter », « Créer mon compte », « Trouver un artisan », « Apprendre », « Chercher du
  travail » ; messages d'erreur reformulés.
- **Page d'aide** `/aide` : quatre étapes numérotées et cinq questions fréquentes.

## 4. Endpoints (préfixe `/api/v1/`)

| Chemin | Rôle |
| --- | --- |
| `GET/POST housing/properties/`, `GET/PATCH …/{id}/`, `POST …/{id}/{publish,close,contact}/` | Logements |
| `POST housing/properties/{id}/photos/`, `DELETE …/photos/{photo}/` | Photos |
| `POST housing/properties/{id}/visits/`, `GET housing/visits/?as=visitor\|owner`, `POST housing/visits/{id}/{accept,decline,cancel}/` | Visites |
| `GET housing/mine/` | Mes logements |
| `GET domestic/services/`, `GET domestic/offers/`, `GET domestic/offers/{id}/` | Annuaire public |
| `GET/PUT/DELETE domestic/offers/mine/`, `POST …/mine/{publish,pause}/` | Ma fiche |
| `GET admin/housing/`, `GET admin/domestic/` + `POST …/{id}/{suspend,restore}/` | Administration |
| `POST reports/` (types `property`, `domestic_offer`) | Signalements |

Routes frontend : `/logements`, `/logements/nouveau`, `/logements/:id`, `/logements/:id/modifier`, `/mes-logements`,
`/mes-visites`, `/domestiques`, `/domestiques/:id`, `/mes-offres-domestiques`, `/aide` ;
`/admin-dashboard/housing` et `/admin-dashboard/domestic`.

## 5. Modèles et migrations

Nouveaux : `Property`, `PropertyPhoto`, `VisitRequest`, `DomesticOffer`. Modifiés : `Conversation.property` (contexte
exclusif parmi demande / candidature / annonce / logement, contrainte en base), type de notification `HOUSING`.
Migrations : `housing/0001`, `domestic/0001`, `messaging/0006`, `notifications/0006`.

## 6. Tests

- Backend : **36 tests dédiés** (logements 19, aide à domicile 17) : confidentialité de l'adresse et du numéro,
  consentement, contrainte en base, créneaux de visite, droits du propriétaire et du visiteur, photos, filtres,
  modération, signalements, absence du numéro côté administration.
- Frontend : **8 tests** (`phase9.test.tsx`) et mise à jour des tests de l'accueil et de la navigation.
- Vérification en direct : API réelle (comptes temporaires supprimés) et Edge à 390 px : le public ne voit ni l'adresse
  précise ni le numéro ; un membre vérifié voit le numéro et les boutons d'appel ; l'adresse apparaît dans « Mes visites »
  après acceptation ; aucun débordement horizontal.

## 7. Limites assumées

- La plateforme ne vérifie ni l'identité des domestiques ni leurs références, ni la propriété des logements (le badge
  de vérification de la phase 7 reste le moyen de renforcer la confiance).
- Pas de calendrier de disponibilité des visites côté propriétaire (seulement le créneau de 45 minutes et les heures
  d'ouverture 7 h–19 h).
- Pas de carte ni de recherche par distance ; les logements se filtrent par région et quartier.
- Pas de paiement, de contrat de bail ni d'état des lieux.
- Une seule fiche d'aide à domicile par compte ; pas de photo pour ces fiches (vie privée).
- La simplification de l'interface porte sur l'accueil, la navigation, l'aide et les nouveaux écrans ; les écrans
  internes denses (espaces professionnel, recruteur, formateur) restent à simplifier.

## 8. Commandes PowerShell

```powershell
docker compose exec backend python manage.py migrate
docker compose exec backend python -m pytest apps/housing apps/domestic -q
cd frontend; npx tsc -b; npx oxlint src; npx vitest run
```
