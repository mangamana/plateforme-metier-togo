# Phase 5 — Formation et apprentissage

Statut : **terminée, en attente de validation.** La phase 6 n'est pas commencée.

## 1. Diagnostic de l'existant (avant la phase)

| Existant réutilisé | Usage en phase 5 |
|---|---|
| Rôles `TRAINER`, `LEARNER`, `TRAINING_CENTER`, permission `HasRole` | Qui peut publier, postuler, gérer un centre |
| `OrganizationProfile` (type « Centre de formation ») | Le centre ; ajout de `OrganizationMember` pour ses formateurs |
| `TrainerProfile` | Page publique du formateur (créé automatiquement à la première formation) |
| `ProfessionCategory`, `Profession`, `Skill` | Catégorie professionnelle, métier, compétences enseignées et acquises |
| `notifications.notify` | 6 nouveaux types `TRAINING_*` (aucun second système) |
| `apps.core.files`, `AuditLog`, `Location`, `unaccent` | Images, audit, localisation hiérarchique, recherche sans accents |
| `run_scheduled_tasks` | Rappel « la formation commence bientôt » |
| Absent | Aucune application de formation, aucune bibliothèque PDF (ajout de `reportlab`) |

## 2. Ce qui est livré

| Domaine | Fonctionnalités |
|---|---|
| Formations | Titre, description, catégorie, métier, compétences enseignées, objectifs, niveau, prérequis, durée et heures, type (salle, atelier, apprentissage, individuelle, groupe, stage), modalité, prix FCFA ou gratuit, places, dates (début, fin, limite d'inscription), programme, lieu et localité, image, conditions ; 8 statuts ; publication refusée avec la liste précise des champs manquants |
| Catalogue public | Recherche (titre, description, métier, catégorie, compétence, formateur, centre — sans accents), filtres combinables (catégorie, métier, compétence, niveau, type, modalité, région/commune, gratuit, prix, date de début, centre, formateur), tri, pagination, détail |
| Candidatures | Postuler (rôle Apprenant, téléphone vérifié), pas de doublon, places limitées, formation complète/annulée/close refusée, statuts (en attente, en examen, acceptée, refusée, liste d'attente, annulée), annulation puis nouvelle candidature, notifications |
| Espace formateur | Tableau de bord (5 statistiques réelles), création/modification, publication, suspension, archivage, annulation, démarrage, fin, candidatures, apprenants, remarques pédagogiques, modules, séances et présences |
| Suivi pédagogique | Modules (ordre, durée, ressources, disponible/brouillon), progression **calculée** (jamais 100 % artificiel), présences |
| Compétences | Validation par le formateur (parmi les compétences enseignées), niveau, historique ; l'apprenant choisit de les afficher sur son profil public ; elles s'ajoutent aux compétences déclarées sans les remplacer |
| Attestations | PDF Artimets (logo, apprenant, formation, organisme, dates, compétences, identifiant unique), délivrance seulement après validation de la fin de formation, page de **vérification publique**, révocation par l'administration, mention « ni diplôme ni certification reconnue par l'État » |
| Centres | Page publique, liste, tableau de bord (statistiques, programmes), invitation de formateurs par numéro (réponse identique que le numéro existe ou non) avec acceptation |
| Administration | Formations (validation, annulation, archivage), candidatures, modules, progression, présences, compétences, attestations (révocation), signalements, membres de centres |

## 3. Règles garanties par le backend

- Un apprenant ne voit que ses candidatures ; un formateur ne gère que ses formations (ou celles de son centre) ; tout le reste répond **404**.
- Publier exige rôle, téléphone vérifié et informations obligatoires ; `TRAINING_REQUIRE_APPROVAL=true` ajoute la validation par un administrateur.
- Accepter est transactionnel (verrou de ligne) : jamais plus d'acceptés que de places (409 sinon) ; la formation passe seule à « Complète » et revient à « Publiée » si une place se libère.
- Le formateur ne voit le téléphone d'un apprenant qu'une fois la candidature acceptée ; le catalogue n'expose jamais téléphone, e-mail ni nom complet d'un formateur.
- Démarrer une formation ferme les inscriptions et clôture proprement les candidatures non acceptées ; modules et présences exigent une formation démarrée.
- Une attestation n'existe qu'après validation de la fin de formation par une personne autorisée ; une seule par apprenant ; son contenu est figé à la délivrance ; l'apprenant ne peut pas se la délivrer.
- Vérification publique limitée en débit (60/heure) ; limites sur la création de formations et les candidatures.

## 4. Modèles de données ajoutés

`Training`, `TrainingImage`, `TrainingModule`, `TrainingSession`, `TrainingApplication`, `ModuleProgress`, `TrainingAttendance`, `AcquiredSkill`, `TrainingCertificate`, `TrainingReport` (application `training`) ; `OrganizationMember` (application `organizations`). Contraintes SQL : une candidature par (formation, apprenant), une progression par (candidature, module), une présence par (séance, candidature), une compétence par (candidature, compétence), un signalement ouvert par (formation, auteur), identifiant d'attestation unique.

## 5. Pages frontend

Publiques : `/formations`, `/formations/:id`, `/formateurs/:id`, `/centres-de-formation`, `/centres-de-formation/:slug`, `/verification-attestation[/:code]`.
Apprenant : `/mes-formations`, `/mes-formations/:id`, `/mes-competences`, `/mes-attestations`.
Formateur : `/espace-formateur`, `/espace-formateur/formations/nouvelle`, `/…/:id`, `/…/:id/modifier`.
Centre : `/espace-centre`.

## 6. Variables d'environnement ajoutées (sans secret)

`TRAINING_REQUIRE_APPROVAL`, `TRAINING_REMINDER_DAYS`, `PUBLIC_APP_URL`, `THROTTLE_TRAINING_CREATE_RATE`, `THROTTLE_TRAINING_APPLY_RATE`, `THROTTLE_CERTIFICATE_VERIFY_RATE` (voir `.env.example`).

## 7. Lancer et tester (PowerShell)

```powershell
docker compose up -d --build                      # reconstruit le backend (reportlab)
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py run_scheduled_tasks

docker compose exec backend pytest                # 322 tests
docker compose exec backend pytest apps/training  # 62 tests de la phase 5
docker compose exec backend ruff check .
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml

cd frontend
npm run typecheck
npm run lint
npm test                                          # 118 tests
npm run build
```

Vérifier le module à la main : http://localhost:5173/formations (catalogue), puis activer le rôle Formateur dans « Mon espace », créer et publier une formation, postuler avec un second compte (rôle Apprenant), accepter, démarrer, valider la fin de formation et délivrer l'attestation.

## 8. Résultats réellement obtenus

| Vérification | Résultat |
|---|---|
| Tests backend (`pytest`, Docker) | **322 réussis**, 0 échec (260 existants + 62 nouveaux) |
| Tests frontend (`vitest`) | **118 réussis**, 0 échec (91 existants + 27 nouveaux) |
| `ruff check` / `ruff format --check` | propres |
| `makemigrations --check` | aucune migration manquante |
| Schéma OpenAPI (`--fail-on-warn`) | valide, sans avertissement |
| TypeScript / oxlint | sans erreur ni avertissement |
| Build de production | OK ; JS initial **135 Ko gzip** (budget 200 Ko) |
| Parcours API réel (pile Docker) | OK : création, publication refusée si incomplète, catalogue, candidature (doublon refusé), acceptation, formation complète, candidature du formateur refusée, démarrage, modules, progression 50 %, présence, attestation refusée avant validation, validation, attestation PDF (73 Ko), vérification publique (inconnue → 404), notifications |
| Parcours navigateur réel (Edge, 390 px) | OK : catalogue, détail et candidature, espace apprenant, attestations, vérification (avec et sans connexion), tableau de bord formateur, gestion et acceptation, formulaire de création ; aucun débordement horizontal |
| Rendu du PDF | Relu en image : logo, titre, apprenant, formation, dates, identifiant, lien de vérification et mention non officielle présents |

Les comptes, formations et attestations du parcours réel ont été supprimés ensuite.

## 9. Limites connues

- Pas de paiement ni de Mobile Money (hors périmètre) : le prix est indicatif, le règlement se fait hors plateforme.
- Pas d'évaluation notée des apprenants ni d'avis sur les formations (non demandés dans cette phase) ; la réputation affichée est celle du profil professionnel lié.
- « Suspendre » une formation la remet en brouillon (retrait du catalogue) ; les apprenants déjà acceptés conservent leur place.
- Ressources d'un module : texte libre (liens, matériel) ; pas de dépôt de fichiers.
- Pas de promotion automatique depuis la liste d'attente : le formateur décide.
- Les préfectures et communes ne sont pas encore importées (référentiel officiel en attente) : la localisation se fait par région et quartier.
- Le rappel de début de formation et l'expiration dépendent de `run_scheduled_tasks`, à planifier.
- Pas de test navigateur automatisé (Playwright) ; le parcours navigateur a été vérifié par script de contrôle.
- L'APK de test pointe vers l'adresse du PC ; il ne contient pas l'application (voir `mobile/README.md`).
