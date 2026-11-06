# Phase 8 — Marketplace, IA, voix, langues locales, paiements

Principe directeur : **rien n'est simulé en se faisant passer pour réel**. Sans fournisseur d'IA, de transcription ou de
paiement configuré, la plateforme le dit explicitement (erreur 503 avec un code stable) et l'interface l'affiche.

## 1. Diagnostic de départ

| Constat (fin de phase 7) | Décision |
| --- | --- |
| Messagerie avec contexte « demande » ou « candidature », type de message `AUDIO` prévu mais désactivé. | Contexte « annonce » ajouté ; messages vocaux activés. |
| Aucun module de vente/location, d'IA, d'abonnement. | Trois nouvelles applications : `marketplace`, `assistant`, `billing`. |
| Super Dashboard (phase 7) avec registre de modération et signalements génériques. | Annonces, formules et transactions intégrées au dashboard existant. |
| Aucune préférence de langue. | `User.preferred_language` + architecture de traduction avec repli sur le français. |

## 2. Marketplace (`apps/marketplace`)

- **Annonces** : vente ou location de matériel ; brouillon → publiée ⇄ suspendue (modération) → clôturée ; prix indicatif
  en FCFA ; photo unique nettoyée par le pipeline d'images existant.
- **Réservations de location** : demande → acceptation/refus par le propriétaire, annulation par le locataire. Deux
  réservations **acceptées** ne peuvent jamais se chevaucher : vérification applicative sous verrou **et** contrainte
  PostgreSQL d'exclusion (`btree_gist`, `daterange`). Des demandes en attente peuvent se chevaucher.
- **Contact** : conversation de messagerie rattachée à l'annonce (une par couple annonce–participants).
- **Aucune fausse transaction** : l'interface rappelle que la plateforme met en relation et qu'aucun paiement n'a lieu.
- Signalement (`POST /reports/`, type `listing`), suspension et restauration par l'administration, notifications.

## 3. IA, recherche, recommandations (`apps/assistant`)

| Fonction | Fournisseur requis ? | Comportement |
| --- | --- | --- |
| Recherche en langage naturel `GET /ai/search/?q=` | Non | Extraction de mots-clés (mots vides retirés, indices d'intention) puis recherche sur les **données publiques réelles** ; la réponse indique `mode: keywords` et les mots retenus. |
| Recommandations `GET /ai/recommendations/` | Non | Métier/catégories du profil → offres, formations, annonces réelles ; à défaut, publications récentes, avec la raison affichée. |
| Assistant `POST /ai/assistant/` | **Oui** | Sans fournisseur : `503 ai_not_configured`, jamais de réponse inventée. Avec fournisseur : réponse fondée sur des extraits publics fournis par le serveur. |
| Aide à la rédaction `POST /ai/writing-help/` | **Oui** | Idem ; consigne : ne rien ajouter qui ne figure pas dans le texte. |
| Transcription `POST /ai/transcribe/` | **Oui** (moteur) | Sans moteur : `503 transcription_not_configured`. Audio validé (extension + signature + taille) avant envoi. |

Configuration par variables d'environnement uniquement (jamais côté frontend) : `AI_PROVIDER` (`none`, `anthropic`,
`openai_compatible`), `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL`, `TRANSCRIPTION_PROVIDER`, `TRANSCRIPTION_API_KEY`, etc.
Aucun numéro de téléphone, e-mail ou document privé n'est transmis au fournisseur. Les fournisseurs sont isolés dans
`providers.py` ; ajouter le prochain revient à y écrire une fonction.

## 4. Voix

- **Messages vocaux** `POST /conversations/{id}/audio/` : WebM, OGG, MP3, M4A, WAV ; signature vérifiée (l'extension seule
  ne suffit pas), 5 Mo par défaut (`AUDIO_MAX_MB`), nom aléatoire, **stockage privé**, lecture réservée aux deux
  participants via la route authentifiée existante (`Cache-Control: private, no-store`).
- **Interface** : l'enregistrement utilise `MediaRecorder` ; le micro n'est demandé qu'au clic. Si le navigateur ne le
  gère pas, le bouton n'apparaît pas.
- **Recherche vocale** : proposée seulement si un moteur de transcription est configuré ; sinon le message le dit.

## 5. Langues locales

Français (référence et repli), Éwé (`ee`), Mina/Gen (`gej`), Kabyè (`kbp`) préparés.
`src/i18n/` : `fr.ts` (clés de référence), un fichier par langue locale (vide pour l'instant), `context.ts` (`translate`,
`useT`), sélecteur dans « Mon compte ». Une clé absente s'affiche en français, avec un avis explicite. **Aucune traduction
n'a été inventée** : elles doivent être fournies par des traducteurs locaux, puis ajoutées dans `ee.ts`, `gej.ts`, `kbp.ts`.
La préférence est enregistrée sur le compte (`PATCH /auth/me/`, champ `preferred_language`) et mémorisée localement.
Seules les chaînes de la phase 8 passent par `t()` ; la migration du reste de l'interface est un travail à planifier.

## 6. Abonnements et paiements (`apps/billing`)

- **Modèle indépendant du prestataire** : `Plan` (administrable), `Subscription` (une seule active par membre),
  `Transaction` (statuts `PENDING/SUCCEEDED/FAILED/CANCELLED`, clé d'idempotence unique par membre, `is_test`),
  `ProviderEvent` (événement déjà traité).
- **Aucune donnée de paiement sensible** : ni numéro de carte, ni code PIN, ni mot de passe de paiement.
- **Montant fixé par le serveur** : le client n'envoie que le code de formule et une clé d'idempotence.
- **Formule gratuite** : activée immédiatement, sans transaction.
- **Formule payante** : transaction `PENDING` ; l'abonnement n'est activé qu'après une confirmation serveur-à-serveur
  `POST /billing/webhook/` dont la **signature HMAC-SHA256** (`X-Signature: sha256=…`, secret `PAYMENT_WEBHOOK_SECRET`) est
  vérifiée, avec contrôle du montant et de la devise, et **idempotence** (un événement rejoué n'agit qu'une fois).
- **`PAYMENT_PROVIDER`** : `none` (défaut) → les formules payantes répondent `503 payments_not_configured` et l'interface
  le dit ; `test` → environnement de test clairement affiché (« aucun argent réel »), confirmation de test, transactions et
  abonnements marqués `TEST`. **Aucun prestataire réel (Mobile Money, carte) n'est branché** : il faut un compte marchand,
  ses identifiants et l'adaptateur correspondant (créer la transaction chez le prestataire, traduire son webhook).
- **Échéances** : `run_scheduled_tasks` expire les abonnements échus et envoie un rappel unique 5 jours avant.
  « Renouvellement » = rappel : la plateforme ne débite jamais automatiquement.

## 7. Administration (Super Dashboard)

Nouvelles pages : **Marketplace** (suspension/restauration motivées), **Abonnements** (création et modification des
formules, retrait sans suppression), **Transactions** (lecture seule). Actions journalisées (`plan.created`, `plan.updated`,
`listing.suspended_by_admin`…). Django Admin expose aussi les modèles, les transactions y étant en lecture seule.

## 8. Endpoints (préfixe `/api/v1/`)

| Chemin | Rôle |
| --- | --- |
| `GET/POST marketplace/listings/`, `GET/PATCH …/{id}/`, `POST …/{id}/{publish,close,cover,contact}/` | Annonces |
| `GET marketplace/mine/`, `GET …/{id}/availability/`, `POST …/{id}/reservations/` | Mes annonces, calendrier, réservation |
| `GET marketplace/reservations/?as=renter\|owner`, `POST …/{id}/{accept,decline,cancel}/` | Réservations |
| `GET ai/status/`, `GET ai/search/`, `GET ai/recommendations/`, `POST ai/{assistant,writing-help,transcribe}/` | IA et voix |
| `POST conversations/{id}/audio/` | Message vocal |
| `GET ui-languages/`, `PATCH auth/me/` | Langues, préférence |
| `GET billing/{status,plans}/`, `GET/PATCH billing/subscription/`, `POST billing/subscribe/` | Formules et souscription |
| `GET billing/transactions/[{id}/]`, `POST billing/transactions/{id}/test-confirm/`, `POST billing/webhook/` | Transactions, test, webhook |
| `GET/POST admin/plans/`, `PATCH admin/plans/{id}/`, `GET admin/transactions/`, `GET admin/marketplace/` + actions | Administration |

Routes frontend : `/marketplace`, `/marketplace/nouvelle`, `/marketplace/:id`, `/marketplace/:id/modifier`, `/mes-annonces`,
`/mes-reservations`, `/assistant`, `/subscriptions` (`/billing` y redirige), `/transactions`,
`/admin-dashboard/{marketplace,plans,transactions}`.

## 9. Modèles et migrations

Nouveaux : `Listing`, `Reservation`, `Plan`, `Subscription`, `Transaction`, `ProviderEvent`. Modifiés : `Conversation.listing`
(contexte exclusif parmi demande / candidature / annonce, contrainte vérifiée en base), `User.preferred_language`, types de
notification `MARKETPLACE` et `BILLING`. Migrations : `marketplace/0001` (extension `btree_gist`), `billing/0001-0002`
(formule « Gratuit » seule, aucun prix inventé), `messaging/0005`, `accounts/0004`, `notifications/0005`.

## 10. Résultats réels des tests

- Backend : **66 tests dédiés** (marketplace 21, facturation 24, assistant/voix/langues 21), dont contrainte PostgreSQL
  d'exclusion, signature de webhook, rejeu, écart de montant, idempotence, audio falsifié, absence de fournisseur.
  Suite complète : voir le rapport de phase.
- Frontend : **10 tests** (`phase8.test.tsx`) : repli de langue, catalogue et filtres, réservation refusée pour
  chevauchement, paiement indisponible / mode test, assistant non configuré, recherche, administration des formules.
- Vérification en direct : API réelle (comptes temporaires supprimés ensuite) et Edge à 390 px, 12 écrans, aucun
  débordement horizontal.

## 11. Limites assumées

- Aucun prestataire de paiement réel, aucun fournisseur d'IA ni de transcription n'est activé : il faut des identifiants.
- Aucune traduction en éwé, mina ou kabyè : architecture seulement.
- Une seule photo par annonce ; pas de paiement ni de caution pour les locations.
- La recherche en langage naturel est lexicale (mots-clés), pas sémantique ; l'IA n'y intervient pas.
- Messages vocaux : pas de transcription automatique ni de limite de durée (seulement de taille).
- Les rappels d'échéance s'appuient sur `run_scheduled_tasks` (à planifier).

## 12. Commandes PowerShell

```powershell
docker compose up -d
docker compose exec backend python manage.py migrate
docker compose exec backend python -m pytest apps/marketplace apps/billing apps/assistant -q
docker compose exec backend python manage.py run_scheduled_tasks
cd frontend; npx tsc -b; npx oxlint src; npx vitest run
```

Variables (voir `.env.example`) : `AI_*`, `TRANSCRIPTION_*`, `AUDIO_MAX_MB`, `PAYMENT_PROVIDER`, `PAYMENT_WEBHOOK_SECRET`.
