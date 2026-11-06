# Phase 4 — Demandes de services, devis, messagerie, notifications et avis

Statut : **terminée, en attente de validation.** La phase 5 n'est pas commencée.

## 1. Ce qui est livré

| Module | Fonctionnalités |
|---|---|
| Demandes (`apps/services`) | Brouillon → publication → prestataire sélectionné → en cours → terminée ; annulation, expiration automatique ; titre, description, catégorie, métier, spécialité, localité, budget min/max facultatif, date souhaitée, urgence, jusqu'à 5 photos/PDF privés ; historique des événements ; compteur de propositions |
| Propositions (`apps/quotes`) | Description, montant FCFA, délai, date de disponibilité, conditions, validité, pièce jointe facultative ; statuts En attente / Acceptée / Refusée / Retirée / Expirée ; une proposition active par professionnel et par demande ; une seule acceptation par demande ; acceptation transactionnelle qui clôt proprement les autres ; **aucun paiement** |
| Messagerie (`apps/messaging`) | Conversations (2 participants par demande), messages texte, pièces jointes validées (PDF/JPG/PNG/WebP, 5 Mo, 3 par message), horodatage, lu/non lu et compteurs, accusés de lecture, blocage, signalement ; modèle prêt pour des messages vocaux |
| Notifications (`apps/notifications`) | Nouvelle demande correspondante, proposition reçue/acceptée/refusée, nouveau message (regroupé), nouvel avis, changement de statut, rappels ; liste, non lues, tout lire, redirection vers la cible, préférences par type |
| Avis (`apps/reviews`) | Qualité, délais, communication, professionnalisme et note globale (1–5), commentaire facultatif ; moyenne et nombre sur le profil public ; tri ; signalement ; réponse unique du professionnel ; modération dans l'administration |
| Administration | Demandes (lecture seule, statistiques, retrait d'une demande abusive), propositions, signalements d'utilisateurs et d'avis, masquage/rétablissement d'avis, notifications ; conversations en métadonnées seulement |
| Frontend | Espace client (mes demandes, création/modification, détail, comparaison des propositions, détail d'une proposition, avis), espace professionnel (demandes disponibles filtrées, détail + formulaire de devis, mes propositions, mes prestations, avis reçus), messagerie, notifications + préférences, compteurs dans l'en-tête, avis sur le profil public |

## 2. Règles métier garanties **par le backend**

- Seul le client propriétaire voit et modifie sa demande (404 pour un tiers : aucune fuite d'existence).
- Un professionnel ne voit **jamais** le téléphone, l'e-mail, le nom de famille complet ni l'adresse précise du client ; l'adresse n'est révélée qu'au prestataire retenu.
- Répondre exige : rôle Professionnel, profil publié, téléphone vérifié, demande ouverte et qui n'est pas la sienne.
- Une proposition active par professionnel/demande (contrainte SQL partielle) ; après refus, pas de nouvelle proposition ; après retrait, oui.
- Une seule proposition acceptée par demande (contrainte SQL partielle + verrou `select_for_update`) ; les autres passent à « Refusée » (« Une autre proposition a été retenue »).
- Une proposition expirée ne peut pas être acceptée (et est enregistrée comme expirée).
- Avis : uniquement par le client d'une prestation **terminée**, une fois par prestation, jamais sur sa propre activité, dans les 60 jours ; les avis masqués sont exclus de la moyenne.
- Conversations : seuls les deux participants y accèdent (404 sinon, administrateurs compris). L'administration ne lit les messages que si la conversation a un **signalement ouvert**, et chaque lecture est inscrite au journal d'audit.
- Pièces jointes privées : pas d'URL publique ; téléchargement authentifié et contrôlé, `Cache-Control: private, no-store`, `nosniff`, CSP `sandbox`.
- Limitation de débit sur la création de demandes, propositions, conversations, messages, avis et signalements ; actions sensibles journalisées.

## 3. Cycle de vie d'une demande

`BROUILLON → PUBLIÉE → PRESTATAIRE_SÉLECTIONNÉ → EN_COURS → TERMINÉE`, avec `ANNULÉE` et `EXPIRÉE`.
Dans l'API : `DRAFT, PUBLISHED, PROVIDER_SELECTED, IN_PROGRESS, COMPLETED, CANCELLED, EXPIRED`.
Le professionnel retenu démarre la prestation (`EN_COURS`) ; le client peut la clore depuis `PROVIDER_SELECTED` ou `IN_PROGRESS`.

## 4. Choix techniques

- **Messagerie : REST + interrogation régulière** (8 s dans une conversation ouverte, 30 s pour les compteurs), pas de WebSocket : l'infrastructure actuelle (un seul conteneur Django sans Redis) ne le justifie pas, et le REST reste la base si Channels est ajouté plus tard.
- **Tâches planifiées sans Celery** : `python manage.py run_scheduled_tasks` (expire demandes et propositions, envoie les rappels une seule fois). À programmer côté hébergement (cron / planificateur Windows).
- **Notifications** : appels explicites aux services (pas de signaux cachés). Canal « dans l'application » toujours disponible ; SMS seulement si `NOTIFICATION_SMS_ENABLED=true` **et** un fournisseur réel est configuré ; e-mail indisponible. L'API refuse d'activer un canal indisponible et l'interface n'en propose pas : rien n'est « simulé comme envoyé ».
- Réputation calculée par `apps/profiles/reputation.py` (moyenne, détail par critère, prestations terminées) et exposée sur les profils.

## 5. Variables d'environnement ajoutées (voir `.env.example`)

`REQUEST_VALIDITY_DAYS`, `REQUEST_REMINDER_DAYS`, `REQUEST_MAX_ATTACHMENTS`, `MESSAGE_MAX_ATTACHMENTS`, `MESSAGE_ATTACHMENT_MAX_MB`, `REVIEW_WINDOW_DAYS`, `NOTIFICATION_SMS_ENABLED`, `THROTTLE_REQUEST_CREATE_RATE`, `THROTTLE_PROPOSAL_CREATE_RATE`, `THROTTLE_MESSAGE_RATE`, `THROTTLE_CONVERSATION_RATE`, `THROTTLE_REVIEW_RATE`, `THROTTLE_ABUSE_REPORT_RATE`. Aucun secret.

## 6. Lancer et tester (PowerShell)

```powershell
docker compose up -d --build        # applique aussi les migrations au démarrage
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py run_scheduled_tasks

docker compose exec backend pytest                     # 260 tests
docker compose exec backend ruff check .
docker compose exec backend ruff format --check .
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml

cd frontend
npm run typecheck
npm run lint
npm test                                               # 91 tests
npm run build
```

## 7. Résultats réellement obtenus

| Vérification | Résultat |
|---|---|
| Tests backend (`pytest`, Docker) | **260 réussis**, 0 échec (178 existants + 82 de la phase 4 : demandes 27, propositions 20, messagerie 12, notifications 6, avis 17) |
| Tests frontend (`vitest`) | **91 réussis**, 0 échec (63 existants + 28 nouveaux) |
| `ruff check` / `ruff format --check` | propres |
| `makemigrations --check` | aucune migration manquante |
| Schéma OpenAPI (`--fail-on-warn`) | valide, sans avertissement |
| TypeScript (`tsc -b`) / oxlint | sans erreur ni avertissement |
| Build de production | OK ; JS initial **134 Ko gzip** (budget 200 Ko), pages chargées à la demande |
| Parcours API réel (pile Docker) | OK : demande → publication → notification → proposition (doublon refusé) → conversation/messages/lu → acceptation (2ᵉ refusée) → avis refusé avant la fin → démarrage → fin → avis (doublon refusé) → moyenne sur le profil public ; données privées absentes pour le pro |
| Parcours navigateur réel (Edge, 390 px) | OK : mes demandes, détail, formulaire, messages, conversation, notifications, profil public avec avis, espace pro ; aucun débordement horizontal |

Les comptes et données du parcours réel ont été supprimés ensuite.

Tests obligatoires du cahier — correspondance : création de demande client, visiteur ne peut pas publier, professionnel consulte les demandes, envoi/acceptation d'une proposition, impossibilité d'accepter deux propositions (service **et** contrainte SQL), conversation privée, envoi/lecture de messages, création/lecture de notifications, avis après prestation terminée, refus avant fin, permissions par rôle : tous couverts côté backend et, pour l'interface, côté frontend.

## 8. Limites connues (non cachées)

- Pas de temps réel (WebSocket) : latence de quelques secondes sur les messages.
- Pas de SMS ni d'e-mail réels : aucun fournisseur configuré ; seule la notification dans l'application existe.
- Messages vocaux : architecture prête (`kind=AUDIO`) mais non implémentés.
- Les localités sous la région (préfectures, communes) ne sont pas encore importées (référentiel officiel en attente, décision D-11) : la demande se localise au niveau région + quartier en texte libre.
- La recherche de professionnels (page « Explorer ») n'existe pas encore : un client contacte des professionnels via les propositions reçues.
- Les tâches planifiées (`run_scheduled_tasks`) doivent être déclenchées par l'hébergement ; sinon les demandes n'expirent pas toutes seules.
- Aucun paiement : le règlement se fait hors plateforme, l'interface le rappelle.
- Pas encore de tests de bout en bout automatisés dans un navigateur (le parcours navigateur a été fait manuellement par script de contrôle).
