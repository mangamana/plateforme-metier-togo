# Phase 6 — Emploi, recrutement et missions temporaires

Statut : **terminée, en attente de validation.**

## 1. Diagnostic de l'existant

| Existant réutilisé | Usage en phase 6 |
|---|---|
| Rôle `RECRUITER` (validé par l'administration), `OrganizationProfile` (entreprise, atelier…) | Qui publie une offre d'emploi ; l'organisation signe l'offre et a une page publique |
| `ProfessionalProfile` : disponibilité (4 statuts) | Étendue (voir §4) ; profil public et portfolio consultés par le recruteur |
| `ProfessionCategory`, `Profession`, `Skill`, `Location` | Catégorie, métier, compétences recherchées, localisation hiérarchique |
| Messagerie (phase 4) | **Généralisée** : une conversation peut désormais porter sur une candidature (voir §3) |
| Notifications, `apps.core.files`, audit, `run_scheduled_tasks` | 3 nouveaux types `JOB_*`, CV privé, journal, expiration des offres |
| Absent | Aucun module d'offres, de candidatures ni d'entretiens |

## 2. Ce qui est livré

| Domaine | Fonctionnalités |
|---|---|
| Offres | 8 types (emploi permanent/CDD, stage, apprentissage, mission temporaire/à la journée, travail occasionnel, prestation ponctuelle), 4 modalités (présentiel, distance, hybride, sur site client), tous les champs demandés, 8 statuts, publication refusée avec la liste précise des champs manquants, validation administrative optionnelle |
| Missions | Date et heure de début/fin, durée estimée, nombre de personnes, budget, lieu, conditions, modalités de sélection ; **adresse précise révélée au seul candidat accepté** ; option « Besoin urgent » affichée distinctement **sans modifier le classement** |
| Stages et apprentissages | Date de fin obligatoire ; avertissement explicite (cadre de formation, règles propres) : jamais présentés comme des emplois ordinaires |
| Candidatures | Profil Artimets, message, CV privé (PDF/image, 10 Mo, signature vérifiée), statuts (envoyée, en examen, présélectionnée, entretien proposé, acceptée, refusée, retirée), pas de doublon, retrait, nouvelle candidature après retrait, note interne du recruteur jamais visible du candidat |
| Entretiens | Date, heure, modalité (personne, téléphone, en ligne via lien fourni), lieu/lien, message ; le candidat accepte, refuse ou demande une modification motivée ; annulation ; une nouvelle proposition remplace l'ancienne ; aucune visioconférence intégrée |
| Disponibilité | Immédiate, à partir d'une date, temps partiel, missions ponctuelles, non disponible (+ statuts historiques « Occupé », « Sur rendez-vous ») ; recherche réservée aux recruteurs, **données publiques uniquement** |
| Recherche | Mot-clé (sans accents), catégorie, métier, compétence, type, modalité, expérience, région/commune, rémunération, date de publication, télétravail, urgence, tri ; filtres combinables, pagination |
| Espaces | Candidat : tableau de bord, candidatures, entretiens, disponibilité. Recruteur : tableau de bord et statistiques réelles, publication, gestion des candidatures et entretiens, recherche de professionnels, page publique du recruteur |
| Administration | Validation, suspension d'offres frauduleuses (non annulable par le propriétaire), rétablissement ; candidatures et entretiens en lecture seule (CV et notes jamais affichés) |

## 3. Choix techniques

- **Une table `Opportunity`** pour offres et missions (`kind` dérivé du type) ; l'API expose `/jobs/` et `/missions/` (et `/job-applications/`, `/mission-applications/`). Le détail et les actions passent par `/jobs/{id}/` pour les deux familles.
- **Messagerie réutilisée** : `Conversation.request` devient facultatif et `Conversation.job_application` est ajouté, avec une contrainte « exactement un contexte » et une conversation unique par paire et par candidature. Les conversations de demandes de services sont inchangées (tests existants verts).
- **Mission** : le publicateur peut accepter directement une candidature reçue ; pour un emploi, le parcours normal passe par l'examen.
- Dès que le nombre de postes est atteint, l'offre passe seule à « Pourvue » ; les candidatures restantes restent traitables (refus).
- Le téléphone d'un candidat n'est communiqué qu'après acceptation.
- `JOBS_REQUIRE_APPROVAL=true` envoie chaque publication en validation administrative (désactivé par défaut en développement).

## 4. Modèles de données

Nouveaux (application `jobs`) : `Opportunity`, `JobApplication`, `Interview`. Modifiés : `Conversation` (contexte candidature), `ProfessionalProfile` (statuts `FROM_DATE`, `PART_TIME`, `MISSIONS_ONLY` + champ `available_from`), `NotificationType` (`JOB_APPLICATION`, `JOB_STATUS`, `JOB_INTERVIEW`). Contraintes : une candidature par (offre, candidat), contexte unique de conversation. Migrations : `jobs.0001`, `messaging.0004`, `notifications.0003`, `profiles.0003` (aucune migration déjà appliquée n'a été modifiée).

## 5. Pages frontend

Publiques : `/emplois`, `/missions`, `/emplois/:id`, `/missions/:id`, `/recruteurs/:slug`.
Candidat : `/espace-candidat`, `/espace-candidat/candidatures`, `/espace-candidat/entretiens`, `/espace-candidat/disponibilite`.
Recruteur : `/espace-recruteur`, `/espace-recruteur/offres/nouvelle`, `/…/offres/:id`, `/…/offres/:id/modifier`, `/espace-recruteur/professionnels`.

## 6. Variables d'environnement ajoutées (sans secret)

`JOBS_REQUIRE_APPROVAL`, `THROTTLE_JOB_CREATE_RATE`, `THROTTLE_JOB_APPLY_RATE`.

## 7. Lancer et tester (PowerShell)

```powershell
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py run_scheduled_tasks   # expire les offres dont la date limite est passée

docker compose exec backend pytest                 # suite complète
docker compose exec backend pytest apps/jobs       # 61 tests de la phase 6
docker compose exec backend ruff check .
docker compose exec backend python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml

cd frontend
npm run typecheck; npm run lint; npm test; npm run build
```

## 8. Limites

- Pas de paiement, de commission ni d'abonnement (hors périmètre).
- Entretiens : aucune visioconférence intégrée (lien externe saisi par le recruteur) ; pas de rappel automatique la veille.
- Les stages et apprentissages portent un avertissement générique : aucune vérification des conventions ou des règles légales applicables n'est faite.
- Les recruteurs n'ont pas de sous-comptes : seuls le créateur de l'offre et le propriétaire de l'organisation la gèrent.
- Un recruteur ne peut pas télécharger de documents du candidat autres que le CV joint à la candidature.
- Pas de test navigateur automatisé (Playwright) ; vérification navigateur faite par script de contrôle.
