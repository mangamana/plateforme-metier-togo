# Synthèse des exigences

> Source : `Cahier_des_charges_Plateforme_Metiers_Togo.docx` (v1.0, octobre 2026) et prompt maître de développement.
> Chaque exigence porte un identifiant réutilisé dans les tests et la feuille de route (`roadmap.md`).
> Statut : **brouillon phase 0 — en attente de validation**.

## 1. Vision et périmètre

- Écosystème national des métiers et compétences : **Apprendre • Travailler • Entreprendre • Transmettre**.
- Pas un simple annuaire : mise en relation, devis, formation, emploi, missions, vérification, réputation.
- Web responsive **mobile-first** + **PWA** (pas d'application native au MVP).
- Pilote à **Lomé**, extension progressive (Tsévié, Kpalimé, Atakpamé, Sokodé, Kara, Dapaong…).
- Nom provisoire « Plateforme Métiers Togo » — **jamais codé en dur** (configuration centralisée).
- Indicateur central : nombre de **mises en relation utiles et abouties**, pas le nombre de comptes.

### Hors MVP (phase 8)
Marketplace de matériels, paiements / commissions, IA et matching avancé, recherche vocale, traduction automatique, application native, appels intégrés, analyses prédictives.

## 2. Rôles

| Code | Rôle | Attribution | Fonctions |
|---|---|---|---|
| — | Visiteur | anonyme | Pages publiques, recherche autorisée |
| `client` | Client / demandeur | auto-activable | Rechercher, publier une demande, recevoir des devis, évaluer |
| `professional` | Professionnel / artisan | auto-activable | Profil, compétences, portfolio, devis |
| `trainer` | Formateur indépendant | auto-activable | Formations, suivi apprenants, validation de compétences |
| `learner` | Apprenant | auto-activable | Candidater, suivre son parcours, carnet de compétences |
| `training_center` | Centre de formation | via organisation | Formateurs, formations, inscriptions, attestations |
| `employer` | Entreprise / recruteur | via organisation | Offres, missions, candidatures |
| `verifier` | Agent de vérification | admin uniquement | Examiner justificatifs, décision motivée |
| `moderator` | Modérateur | admin uniquement | Signalements, avis, contenus |
| `admin` | Administrateur | admin uniquement | Comptes, référentiels, paramètres, statistiques |

Règle : un compte cumule plusieurs rôles ; **toute permission est vérifiée côté serveur**.

## 3. Exigences fonctionnelles

### AUTH — Authentification et comptes
- AUTH-01 Inscription par **numéro de téléphone** (E.164, +228 par défaut) ; e-mail **facultatif**.
- AUTH-02 Vérification du téléphone par **OTP SMS** via prestataire configurable ; mode test **explicitement identifié** en développement.
- AUTH-03 Connexion, déconnexion, rafraîchissement de session, déconnexion de toutes les sessions.
- AUTH-04 Récupération de compte par OTP ; changement de mot de passe.
- AUTH-05 Profil de base puis activation/désactivation de rôles.
- AUTH-06 Préférences : langue, notifications, confidentialité (canaux de contact visibles).
- AUTH-07 Suspension (admin) ; suppression / anonymisation selon obligations de conservation.
- AUTH-08 Limitation des tentatives de connexion et des envois d'OTP.

### PROF — Profils professionnels
- PROF-01 Page publique : photo, nom d'affichage, métier principal, spécialités, présentation, compétences, expérience déclarée, localisation, zone d'intervention, disponibilité, tarifs indicatifs, langues, contacts autorisés.
- PROF-02 Complétion progressive + **indicateur de complétion**.
- PROF-03 Masquer temporairement sa disponibilité ; **disponibilité immédiate** pour missions.
- PROF-04 Distinguer visuellement **déclaré** vs **vérifié** (tarifs, expérience jamais présentés comme certifiés).

### REF — Référentiels
- REF-01 Catégories, métiers, spécialités, compétences gérés par l'admin **sans modification de code** (ajout, modification, désactivation, suppression contrôlée).
- REF-02 Localités : régions → préfectures → communes → quartiers.
- REF-03 Référentiels traduisibles (fr d'abord ; ewe, mina, kabiyè ensuite).

### PORT — Portfolio
- PORT-01 Réalisation : titre, description, métier/spécialité, photos, vidéo.
- PORT-02 Modifier, supprimer, ordonner.
- PORT-03 Images optimisées (compression avant envoi + variantes serveur), suppression des métadonnées EXIF (GPS).

### SRCH — Recherche
- SRCH-01 Texte libre + filtres : métier, catégorie, spécialité, compétences, région, préfecture, commune, quartier, distance, disponibilité, tarif, note, vérification.
- SRCH-02 Tri explicable (pertinence, proximité, disponibilité, avis, vérification), pagination.
- SRCH-03 Affichage liste/cartes + **carte OpenStreetMap** si localisation connue ; **aucune coordonnée inventée**.
- SRCH-04 État vide clair.

### SERV — Demandes de services et devis
- SERV-01 Demande : titre, description, catégorie/métier, localisation, budget indicatif, date souhaitée, photos.
- SERV-02 Devis : description, prix (FCFA), délai, conditions, date d'expiration, message.
- SERV-03 Comparer, demander une précision, accepter, refuser.
- SERV-04 Statuts : brouillon, publiée, propositions reçues, discussion, acceptée, en cours, terminée, annulée, expirée.
- SERV-05 Historique des changements de statut et échanges importants.

### TRAIN — Formations
- TRAIN-01 Publication par formateurs indépendants et centres : titre, métier, description, objectifs, programme, prérequis, niveau, durée, format, lieu, dates, places, prix, conditions, certification éventuelle.
- TRAIN-02 Modifier, désactiver, rechercher.
- TRAIN-03 Inscription / candidature, acceptation/refus, liste des participants.
- TRAIN-04 Suivi de progression, présences, évaluations.
- TRAIN-05 **Carnet numérique de compétences** ; compétences validées par une personne habilitée.
- TRAIN-06 Une attestation privée n'est **jamais** présentée comme diplôme officiel.

### JOB — Emploi et missions
- JOB-01 Types : CDI, CDD, stage, apprentissage, mission temporaire, mission journalière, remplacement, renfort.
- JOB-02 Offre : employeur, métier, description, compétences, localisation, rémunération (si communiquée), horaires, durée, date limite, conditions.
- JOB-03 Recruteur : publier, modifier, clôturer, consulter candidatures et portfolios, présélectionner, organiser entretien/test, changer le statut.
- JOB-04 Candidat : consulter, postuler (message, CV, portfolio), suivre.
- JOB-05 Statuts : reçue, en examen, présélectionnée, entretien/test, acceptée, refusée, retirée.
- JOB-06 Offre expirée/clôturée : plus de candidature.
- JOB-07 Essais pratiques encadrés (pas de prestation gratuite déguisée).

### MSG — Messagerie et notifications
- MSG-01 Conversations privées textuelles, historique.
- MSG-02 Blocage, signalement, anti-spam.
- MSG-03 Architecture prête pour : vocal, images, documents, temps réel.
- MSG-04 Notifications : demandes, devis, candidatures, inscriptions, messages, vérifications.
- MSG-05 Contact téléphone/WhatsApp selon préférences de confidentialité.

### VERIF — Vérification
- VERIF-01 Statuts séparés : téléphone, identité, qualification, organisation.
- VERIF-02 Téléversement de justificatifs ; consultation **réservée aux agents habilités**.
- VERIF-03 Validation, refus motivé, demande de complément, historique (agent, date, résultat, motif).
- VERIF-04 Décision finale **humaine** (IA en assistance seulement, plus tard).
- VERIF-05 Afficher précisément ce qui est vérifié (pas de « profil certifié » global).

### REV — Avis et réputation
- REV-01 Avis uniquement après **interaction identifiable** (prestation, formation, collaboration).
- REV-02 Critères : qualité, délais, communication, professionnalisme, rapport qualité/prix.
- REV-03 Signalement, modération, droit de réponse, contestation.
- REV-04 Avis clients séparés des évaluations pédagogiques/techniques.

### ADM — Administration
- ADM-01 Gestion : utilisateurs, rôles, catégories, métiers, compétences, localités, organisations.
- ADM-02 Gestion : demandes, devis, formations, offres, candidatures, vérifications, avis, signalements.
- ADM-03 Tableau de bord (filtres période/zone).
- ADM-04 **Journal d'audit** : changement de rôle, validation, suspension, suppression, modification des référentiels.
- ADM-05 Paramètres, textes d'aide, politiques, identité de la plateforme (nom, logo, couleurs).

### ORG — Organisations
- ORG-01 Centres de formation et entreprises avec membres et rôles internes révocables.
- ORG-02 Vérification d'organisation.

### Phase ultérieure
- MKT-01..03 Marketplace (annonces vente/location/recherche, signalement, produits réglementés).
- AI-01..05 IA (langage naturel, recommandations explicables, aide à la rédaction, vocal) — **données réelles uniquement**.
- PAY-01 Paiements Mobile Money (Flooz, Mixx by Yas) et cartes — après validation prestataire / réglementation.
- SUB-01 Abonnements freemium (Gratuit, Pro Premium, Organisation).

## 4. Exigences non fonctionnelles

| ID | Domaine | Exigence |
|---|---|---|
| NF-PERF | Performance | Pagination, index de recherche, médias optimisés, pages légères |
| NF-CONN | Faible connectivité | PWA, cache, brouillons locaux, reprise des envois |
| NF-RESP | Responsive | Mobile, tablette, ordinateur ; Android d'entrée de gamme |
| NF-SEC | Sécurité | HTTPS, hachage, contrôle d'accès serveur, limitation, secrets en `.env` |
| NF-APP | Protection applicative | Validation, SQLi, XSS, CSRF, téléversements, accès non autorisés |
| NF-FILE | Fichiers | Taille/type contrôlés, stockage privé, liens temporaires, antivirus si disponible |
| NF-PRIV | Confidentialité | Collecte minimale, consentement, conservation, anonymisation |
| NF-AUDIT | Audit | Traçabilité des actions sensibles |
| NF-AVAIL | Disponibilité | Supervision, journaux, sauvegardes, procédure de restauration testée |
| NF-I18N | Langues | Français initial, ewe / mina / kabiyè prévus |
| NF-A11Y | Accessibilité | Gros boutons, formulaires courts, statut jamais signalé par la couleur seule |
| NF-LOCAL | Contexte Togo | FCFA (XOF, sans décimales), +228, localités togolaises, e-mail facultatif |
| NF-EVOL | Évolutivité | Monolithe modulaire, API `/api/v1/`, tests automatisés, documentation |

## 5. Critères d'acceptation du MVP (cahier § 14.2)

1. Inscription, connexion, gestion des rôles.
2. Profil professionnel, compétences, réalisations.
3. Recherche et consultation des informations publiques.
4. Demande de service → devis.
5. Suivi des statuts et échanges entre les deux parties.
6. Gestion admin des catégories, métiers et signalements.
7. Documents privés accessibles uniquement aux personnes autorisées.
8. Pages principales utilisables sur mobile, erreurs gérées.
9. Aucun bouton sans action réelle.

## 6. Écarts entre le cahier des charges et le prompt maître

| Sujet | Cahier | Prompt maître | Arbitrage proposé |
|---|---|---|---|
| Découpage | 8 phases (0–7), comptes + référentiels + back-office initial en phase 1 | 10 phases (0–9), auth en phase 2 | Suivre le prompt ; avancer le seed des référentiels et l'admin Django minimal en phase 2 |
| Vérification | Partie du MVP (critère « documents privés ») | Phase 7 | Téléphone en phase 2 ; flux justificatifs en phase 7 **avant** l'ouverture du pilote (voir D-12) |
| Organisations | Phase 4 (centres) / 5 (entreprises) | Phase 6 | Modèle `Organization` créé en phase 5 (centres), étendu en phase 6 |
| `docs/cahier-des-charges.md` | Prévu dans l'arborescence | Non demandé | Le `.docx` reste la référence ; ce fichier en est la synthèse traçable |
