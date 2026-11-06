> Conversion Markdown du fichier `Cahier_des_charges_Plateforme_Metiers_Togo.docx` (v1.0, octobre 2026).
> **Le fichier .docx reste la référence.** Ce document facilite la lecture et le suivi des modifications dans Git.

# CAHIER DES CHARGES

Plateforme nationale des métiers,
compétences et opportunités professionnelles du Togo

Apprendre • Travailler • Entreprendre • Transmettre

Version 1.0 — Document de cadrage fonctionnel et technique
Octobre 2026

## Fiche d’identification du projet

| Élément | Description |
|---|---|
| Nom du projet | Nom définitif à déterminer. Le présent document utilise « Plateforme Métiers Togo » comme appellation provisoire. |
| Nature | Plateforme numérique web responsive et PWA de mise en relation, de formation, d’emploi et de valorisation des compétences. |
| Zone de lancement | Pilote initial à Lomé, avec extension progressive à l’ensemble du Togo. |
| Publics | Clients, artisans, professionnels indépendants, formateurs, apprenants, centres de formation, entreprises et recruteurs. |
| Version | 1.0 — base de référence à affiner après validation des choix produit et des contraintes locales. |

## Sommaire

- 1. Contexte et vision
- 2. Objectifs et périmètre
- 3. Utilisateurs et rôles
- 4. Modules et exigences fonctionnelles
- 5. Parcours utilisateurs
- 6. Règles de gestion
- 7. Architecture technique
- 8. Modèle de données
- 9. API indicative
- 10. Interface et expérience utilisateur
- 11. Exigences non fonctionnelles et sécurité
- 12. Modèle économique
- 13. Découpage MVP et feuille de route
- 14. Tests et critères de réception
- 15. Déploiement et indicateurs
- 16. Risques et points à valider

## 1. Contexte et vision

Le projet consiste à créer un écosystème numérique qui rend visibles les métiers, les savoir-faire et les compétences présents au Togo. La plateforme ne doit pas être un simple annuaire de contacts : elle doit accompagner les personnes dans plusieurs étapes de leur parcours professionnel, depuis l’apprentissage jusqu’à l’exercice d’un métier, au développement d’une activité et à la transmission des compétences.

Positionnement : Apprendre • Travailler • Entreprendre • Transmettre.

### 1.1 Domaines couverts

- Artisanat et textile : couture, tissage, broderie, poterie, vannerie, maroquinerie, etc.
- Beauté et esthétique : coiffure, tresses, maquillage, soins et esthétique.
- Agriculture et élevage : production, transformation, élevage, conseil et services agricoles.
- Bâtiment et construction : maçonnerie, plomberie, électricité, peinture, menuiserie, carrelage.
- Bois et métal : menuiserie, soudure, forge, fabrication et réparation.
- Réparation et maintenance : appareils, véhicules, équipements et installations.
- Alimentation et restauration : cuisine, pâtisserie, transformation et vente alimentaire.
- Transport et logistique : livraison, transport, manutention et services associés.
- Services à la personne et services numériques.
- Tout autre métier ajouté et administré depuis le back-office.

## 2. Objectifs et périmètre

### 2.1 Objectif général

Faciliter l’accès aux services, à la formation et aux opportunités professionnelles tout en valorisant les compétences et les savoir-faire locaux.

### 2.2 Objectifs spécifiques

- Permettre aux clients de trouver des professionnels selon le métier, la localisation, les compétences et la disponibilité.
- Donner aux professionnels un profil public, un portfolio et des outils pour recevoir des demandes.
- Permettre aux artisans indépendants et aux centres de formation de publier des formations.
- Faciliter la recherche d’emplois permanents et de missions temporaires.
- Structurer progressivement la vérification des identités, qualifications et expériences.
- Créer un historique de progression et de réalisations pour les apprenants et professionnels.
- Améliorer la visibilité des métiers dans toutes les régions du Togo.

### 2.3 Périmètre fonctionnel

| Inclus dans la vision produit | À prévoir après validation du MVP |
|---|---|
| Comptes et rôles multiples | Marketplace avancée de matériels et matières premières |
| Profils professionnels et portfolios | Paiement intégré et gestion de commissions |
| Recherche et demandes de services | Assistant IA et matching avancé |
| Catalogue de formations et inscriptions | Recherche vocale et traduction automatique en langues locales |
| Emplois, missions et candidatures | Application mobile native |
| Messagerie et notifications de base | Messagerie vocale avancée et appels intégrés |
| Vérification humaine et avis contrôlés | Analyses prédictives et recommandations personnalisées |

## 3. Utilisateurs et rôles

Un même compte peut cumuler plusieurs rôles. Un utilisateur peut, par exemple, être client, couturière, formatrice et apprenante. Les droits sont attribués par rôle et contrôlés côté serveur.

| Rôle | Fonctions principales |
|---|---|
| Visiteur | Consulter les pages publiques et rechercher les contenus autorisés. |
| Client / demandeur | Rechercher un professionnel, publier un besoin, recevoir des devis, échanger et évaluer une prestation. |
| Professionnel / artisan | Créer un profil, gérer compétences et portfolio, recevoir des demandes et publier des services. |
| Formateur indépendant | Créer et gérer des formations, suivre les apprenants et valider leur progression. |
| Apprenant | Rechercher des formations, candidater, suivre son parcours et construire son portfolio. |
| Centre de formation | Gérer une organisation, ses formateurs, ses formations, ses inscriptions et ses attestations. |
| Entreprise / recruteur | Publier des offres d’emploi ou des missions et gérer les candidatures. |
| Agent de vérification | Examiner les justificatifs et soumettre une décision motivée. |
| Modérateur | Traiter les signalements et contenus non conformes. |
| Administrateur | Administrer les comptes, référentiels, annonces, paramètres, rôles et statistiques. |

## 4. Modules et exigences fonctionnelles

### 4.1 Authentification et gestion des comptes

- Inscription avec numéro de téléphone et vérification par code OTP ; l’adresse e-mail peut être proposée en complément.
- Connexion, déconnexion, récupération de compte et changement de mot de passe.
- Création d’un profil de base puis activation d’un ou plusieurs rôles.
- Gestion des préférences de langue, notifications et confidentialité.
- Possibilité de suspendre ou supprimer un compte selon les règles légales et les obligations de conservation.

### 4.2 Profils professionnels et portfolios

- Profil public comprenant nom d’affichage, photo, métier principal, spécialités, description, zone d’intervention et moyens de contact autorisés.
- Informations facultatives : expérience déclarée, tarifs indicatifs, horaires, disponibilité, langues parlées et formations suivies.
- Portfolio composé de photos, vidéos et descriptions de réalisations, classées par spécialité.
- Possibilité de mettre à jour le profil et de masquer temporairement sa disponibilité.
- Les informations vérifiées doivent être clairement distinguées des déclarations de l’utilisateur.

### 4.3 Référentiel des métiers et compétences

- Catégories, métiers, spécialités et compétences gérés par l’administration.
- Possibilité d’associer plusieurs compétences à un professionnel.
- Référentiel extensible : l’ajout d’un métier ne doit pas nécessiter une modification du code.
- Chaque compétence peut être déclarée, documentée ou validée par un évaluateur autorisé.

### 4.4 Recherche et mise en relation

- Recherche par métier, catégorie, spécialité ou mots-clés.
- Filtres par région, préfecture, commune, quartier, rayon, disponibilité, tarif indicatif, note et statut de vérification.
- Affichage en liste et, si la localisation est disponible, sur une carte.
- Classement par pertinence, proximité, disponibilité, compétences, avis et vérification ; les critères de classement doivent rester explicables.
- Prévoir un état vide clair lorsque aucun résultat ne correspond aux filtres.

### 4.5 Demandes de services et devis

- Le client peut publier une demande avec titre, description, catégorie, lieu, budget indicatif, date souhaitée et pièces jointes.
- Les professionnels autorisés peuvent répondre avec un devis, un délai, des conditions et un message.
- Le client peut comparer les propositions, demander une précision, accepter ou refuser un devis.
- Statuts recommandés : brouillon, publiée, propositions reçues, discussion, acceptée, en cours, terminée, annulée, expirée.
- Historiser les changements de statut et les échanges importants.

### 4.6 Formations et apprentissage

- Les artisans indépendants et les centres de formation peuvent publier des formations.
- Fiche formation : titre, métier, objectifs, programme, prérequis, niveau, durée, format, lieu, dates, capacité, coût, conditions et certification éventuelle.
- Gestion des candidatures ou inscriptions, acceptation/refus, liste des participants et suivi de progression.
- Le formateur peut renseigner les compétences travaillées et les évaluations.
- Un carnet numérique peut conserver les compétences acquises, réalisations et attestations.
- Ne pas présenter une attestation comme diplôme officiel si elle ne bénéficie pas de cette reconnaissance.

### 4.7 Emploi et missions

- Publication d’emplois permanents et d’opportunités temporaires : CDI, CDD, stage ou apprentissage selon le cadre applicable, missions journalières, renfort et remplacement.
- Fiche offre : employeur, métier, description, compétences, localisation, rémunération si communiquée, horaires, durée, date limite et conditions.
- Candidature avec profil, CV ou portfolio et message facultatif.
- Suivi des statuts : reçue, en cours d’examen, présélectionnée, entretien/test, acceptée, refusée, retirée.
- Les essais pratiques doivent être encadrés, pertinents et ne pas servir à obtenir gratuitement une prestation commerciale.

### 4.8 Messagerie et notifications

- Messagerie textuelle entre utilisateurs autorisés ; pièces jointes et messages audio pourront être ajoutés progressivement.
- Notifications concernant demandes, devis, candidatures, inscriptions, messages et vérifications.
- Prévoir blocage, signalement et limitation anti-spam.
- Le contact téléphonique ou WhatsApp peut être proposé selon les préférences et les règles de confidentialité.
- Interface initiale en français ; architecture prête pour l’ajout de langues locales.

### 4.9 Vérification et confiance

- Statuts séparés : téléphone vérifié, identité vérifiée, qualification vérifiée et organisation vérifiée.
- Documents justificatifs accessibles uniquement aux agents habilités.
- Processus de vérification humaine avec date, agent, résultat, commentaire et historique.
- L’extraction automatique par IA pourra assister l’analyse mais ne doit pas prendre seule la décision finale.
- Afficher précisément ce qui a été vérifié et ne pas laisser croire qu’un profil entier est certifié si seule une pièce l’a été.

### 4.10 Réputation et évaluations

- Évaluation après une interaction identifiable : prestation, formation ou collaboration.
- Critères possibles : qualité, respect des délais, communication, professionnalisme et rapport qualité/prix.
- Les avis doivent être modérés en cas d’abus, harcèlement, contenu illégal ou conflit d’intérêts.
- Afficher séparément les avis clients et les évaluations pédagogiques ou techniques.
- Prévoir un droit de réponse et une procédure de contestation.

### 4.11 Marketplace de matériels — phase ultérieure

- Publication d’annonces de vente, location, recherche ou échange d’équipements, outils, matières premières et produits professionnels.
- Fiche annonce : titre, catégorie, état, prix, localisation, photos, disponibilité et modalités de contact.
- Signalement des annonces frauduleuses ; règles spécifiques pour les produits réglementés.
- Le paiement intégré et la gestion de livraison ne sont pas requis dans le MVP.

### 4.12 Intelligence artificielle et recommandations — phases ultérieures

- Recherche en langage naturel et aide à la formulation d’une demande.
- Suggestions de professionnels, formations et compétences à partir de critères explicables.
- Assistant de rédaction de profil ou de présentation d’une réalisation.
- Recherche vocale et aide à la compréhension de contenus audio.
- Les recommandations doivent s’appuyer sur des données réelles ; l’IA ne doit jamais inventer un professionnel, une formation, un diplôme ou une offre.

### 4.13 Administration et modération

- Gestion des utilisateurs, rôles, catégories, métiers, compétences, localités et organisations.
- Gestion des demandes, devis, formations, offres, candidatures, vérifications, avis et signalements.
- Tableau de bord avec indicateurs d’activité et filtres par période et zone géographique.
- Journal d’audit des actions sensibles : changement de rôle, validation, suspension, suppression et modification des référentiels.
- Gestion des paramètres, textes d’aide, politiques et contenus de la plateforme.

## 5. Parcours utilisateurs

### 5.1 Client recherchant un artisan

1. Créer un compte ou poursuivre une recherche publique selon les règles choisies.
2. Choisir un métier, préciser la localisation et appliquer les filtres.
3. Consulter les profils, portfolios, avis et statuts de vérification.
4. Publier une demande ou contacter un professionnel.
5. Recevoir et comparer les devis, échanger puis accepter une proposition.
6. Confirmer la fin de la prestation et laisser un avis.

### 5.2 Artisan ou professionnel

1. Créer son compte et activer le rôle professionnel.
2. Renseigner métier, spécialités, zone d’intervention et disponibilité.
3. Ajouter des réalisations au portfolio.
4. Soumettre les justificatifs souhaités à la vérification.
5. Recevoir des demandes, répondre par devis et suivre les prestations.

### 5.3 Apprenant

1. Créer son compte et activer le rôle apprenant.
2. Rechercher une formation par métier, niveau, lieu, format et coût.
3. Consulter le programme et candidater.
4. Suivre l’inscription, les séances et les évaluations.
5. Enrichir son carnet de compétences et son portfolio.

### 5.4 Centre de formation

1. Créer un compte organisation et fournir les informations de l’établissement.
2. Ajouter les formateurs et soumettre les justificatifs nécessaires.
3. Publier des formations et gérer les candidatures.
4. Suivre les présences, résultats, progressions et attestations.
5. Consulter les statistiques de ses activités.

### 5.5 Entreprise ou recruteur

1. Créer un profil d’organisation.
2. Publier un emploi permanent ou une mission temporaire.
3. Consulter les candidatures et portfolios.
4. Contacter les candidats, organiser un entretien ou un test encadré.
5. Mettre à jour le statut de recrutement et clôturer l’offre.

## 6. Règles de gestion

- Un compte utilisateur peut avoir plusieurs rôles, mais chaque action doit vérifier les permissions correspondantes.
- Les données privées (documents d’identité, justificatifs, coordonnées non publiques) ne sont jamais exposées dans les réponses publiques de l’API.
- Une vérification doit être traçable : auteur de la décision, date, statut et motif.
- Un avis n’est publiable que si la plateforme peut rattacher l’évaluation à une interaction identifiable.
- Une offre expirée ou clôturée ne doit plus accepter de nouvelles candidatures.
- Les utilisateurs doivent pouvoir signaler un contenu ou un comportement ; le signalement déclenche un suivi administratif.
- Les suppressions doivent tenir compte des obligations légales, des litiges éventuels et des besoins d’audit ; prévoir archivage ou anonymisation lorsque nécessaire.
- Les tarifs, disponibilités et expériences déclarés par les utilisateurs ne doivent pas être présentés comme certifiés.
- Les rôles d’organisation sont gérés par des membres autorisés et peuvent être révoqués.
- Les paiements intégrés ne sont activés qu’après choix d’un prestataire, validation des frais, règles de remboursement et conformité réglementaire.

## 7. Architecture technique recommandée

Pour le démarrage, privilégier un monolithe modulaire : plus simple à développer, tester, déployer et maintenir qu’une architecture microservices. Les modules pourront être séparés plus tard si le volume et les besoins le justifient.

| Couche | Technologie proposée | Rôle |
|---|---|---|
| Frontend | React + TypeScript + Tailwind CSS | Interface web responsive et PWA. |
| Backend | Python + Django + Django REST Framework | API, règles métier, authentification et administration. |
| Base de données | PostgreSQL + PostGIS | Données structurées et recherche géographique. |
| Authentification | JWT + OTP SMS via prestataire | Connexion et vérification du numéro. |
| Temps réel | Django Channels / WebSocket | Messagerie et notifications temps réel si nécessaire. |
| Tâches asynchrones | Celery + Redis | Envoi de notifications, traitements et tâches différées. |
| Cartographie | OpenStreetMap | Affichage cartographique et géolocalisation. |
| Fichiers | Stockage compatible S3 | Photos, vidéos et documents avec accès contrôlé. |
| Tests | Pytest et tests Django/React | Tests unitaires, intégration et parcours. |
| Déploiement | Docker + reverse proxy HTTPS | Environnements reproductibles et mise en production. |

### 7.1 Organisation indicative du dépôt

```
PLATEFORME-METIERS-TOGO/
├── backend/
│   ├── config/                 # Configuration Django, URLs, ASGI, Celery
│   ├── apps/
│   │   ├── accounts/            # Comptes, rôles, authentification
│   │   ├── profiles/            # Profils personnels et professionnels
│   │   ├── professions/         # Catégories, métiers et compétences
│   │   ├── portfolios/          # Réalisations et médias
│   │   ├── locations/           # Régions, préfectures, communes, quartiers
│   │   ├── services/            # Demandes de services
│   │   ├── quotes/              # Devis et propositions
│   │   ├── training/            # Formations, inscriptions et progression
│   │   ├── employment/          # Emplois, missions et candidatures
│   │   ├── messaging/           # Conversations et messages
│   │   ├── verification/        # Justificatifs et décisions
│   │   ├── reviews/             # Avis et évaluations
│   │   ├── marketplace/         # Annonces de matériels (phase ultérieure)
│   │   ├── notifications/       # Notifications
│   │   └── administration/     # Fonctions administratives spécifiques
│   ├── tests/
│   ├── requirements/
│   ├── manage.py
│   └── Dockerfile
├── frontend/
│   ├── public/
│   └── src/
│       ├── assets/ components/ layouts/ pages/
│       ├── modules/ services/ hooks/ contexts/
│       ├── routes/ types/ utils/
│       └── main.tsx
├── docs/
│   ├── cahier-des-charges.md
│   ├── architecture.md
│   ├── api.md
│   └── database.md
├── docker-compose.yml
├── .env.example
└── README.md
```

## 8. Modèle de données indicatif

Les entités ci-dessous constituent une première base de conception. Les champs, cardinalités, contraintes et index devront être précisés dans le modèle relationnel détaillé.

| Entité | Rôle dans le système |
|---|---|
| User | Identité du compte, coordonnées privées, authentification et statut. |
| Role / UserRole | Rôles disponibles et association plusieurs-à-plusieurs avec les utilisateurs. |
| ProfessionalProfile | Informations professionnelles, présentation, disponibilité et localisation. |
| Organization / OrganizationMember | Centres de formation et entreprises, avec leurs membres et permissions. |
| Category / Profession / Skill | Référentiel des catégories, métiers, spécialités et compétences. |
| ProfessionalSkill | Compétences déclarées ou validées d’un professionnel. |
| PortfolioItem | Réalisations, médias, description et spécialité associée. |
| Location | Région, préfecture, commune, quartier et coordonnées éventuelles. |
| ServiceRequest / Quote | Demandes clients et propositions/devis des professionnels. |
| Training / Enrollment / LearningProgress | Formations, inscriptions et progression des apprenants. |
| JobOffer / JobApplication / Mission | Offres d’emploi, candidatures et missions temporaires. |
| Conversation / Message | Discussions, messages et pièces jointes. |
| Verification | Type de vérification, document privé, décision et historique. |
| Review / Report | Évaluations et signalements. |
| ProductListing | Annonces de vente ou location d’équipements, phase ultérieure. |
| Notification / Subscription / AuditLog | Notifications, abonnements et journal des actions sensibles. |

## 9. API REST indicative

Préfixe commun : /api/v1/. Les routes définitives seront documentées avec les méthodes HTTP, schémas de validation, codes de réponse, permissions et pagination.

| Ressource | Exemples de routes |
|---|---|
| Authentification | /auth/register/ ; /auth/login/ ; /auth/verify-otp/ ; /auth/refresh/ |
| Profils | /profiles/ ; /profiles/{id}/ ; /profiles/me/ |
| Portfolio | /portfolio/ ; /portfolio/{id}/ |
| Métiers | /categories/ ; /professions/ ; /skills/ |
| Recherche | /search/professionals/ ; /search/trainings/ ; /search/jobs/ |
| Services | /service-requests/ ; /service-requests/{id}/ |
| Devis | /quotes/ ; /quotes/{id}/accept/ |
| Formations | /trainings/ ; /trainings/{id}/enrollments/ |
| Emploi | /jobs/ ; /jobs/{id}/applications/ ; /missions/ |
| Messagerie | /conversations/ ; /conversations/{id}/messages/ |
| Vérification | /verifications/ ; /verifications/{id}/status/ |
| Avis et signalements | /reviews/ ; /reports/ |
| Administration | /admin/users/ ; /admin/referentials/ ; /admin/statistics/ |

## 10. Interface et expérience utilisateur

### 10.1 Navigation principale mobile

- Accueil
- Explorer
- Formation
- Emploi
- Profil

### 10.2 Écran d’accueil

- Barre de recherche et choix de localisation.
- Accès rapide aux catégories de métiers.
- Professionnels recommandés et professionnels disponibles.
- Formations populaires et prochaines sessions.
- Offres d’emploi et missions récentes.
- Accès visible à la publication d’une demande de service.

### 10.3 Principes visuels et d’accessibilité

- Identité visuelle proposée : vert profond, orange/jaune chaud et fond clair ; le nom et le logo restent à définir.
- Typographie lisible, boutons suffisamment grands et formulaires courts.
- Conception mobile-first, car une partie importante des utilisateurs accédera au service depuis un téléphone.
- Limiter le poids des images et proposer une compression avant envoi.
- Prévoir des messages d’erreur compréhensibles et des états de chargement, de succès et d’absence de résultat.
- Ne pas dépendre uniquement de la couleur pour signaler un statut.

## 11. Exigences non fonctionnelles et sécurité

| Domaine | Exigence |
|---|---|
| Performance | Pages courantes rapides, pagination, indexation des recherches et optimisation des médias. |
| Disponibilité | Surveillance, journalisation, sauvegardes régulières et procédure de restauration. |
| Faible connectivité | PWA, pages légères, brouillons locaux et reprise des envois lorsque possible. |
| Responsive | Compatibilité mobile, tablette et ordinateur avec tests sur navigateurs courants. |
| Sécurité | HTTPS, mots de passe hachés, contrôle d’accès côté serveur, limitation des tentatives et gestion sécurisée des secrets. |
| Protection applicative | Validation des entrées, protections contre SQLi, XSS, CSRF, téléversements dangereux et accès non autorisés. |
| Fichiers | Limites de taille/type, analyse antivirus si disponible, stockage privé des documents sensibles et liens temporaires. |
| Confidentialité | Collecte minimale, information claire, consentement lorsque requis et règles de conservation. |
| Audit | Traçabilité des actions administratives et des décisions de vérification. |
| Évolutivité | Architecture modulaire, API versionnée, tests automatisés et documentation. |

La conformité juridique doit être étudiée avant le lancement : protection des données personnelles au Togo, conditions de traitement des données, hébergement, consentement, droits des personnes, conservation, paiements et obligations éventuelles des intermédiaires. Ce cahier des charges ne constitue pas un avis juridique.

## 12. Modèle économique envisagé

Modèle freemium à valider avec les utilisateurs pilotes.

| Offre | Fonctions possibles |
|---|---|
| Gratuit / Découverte | Créer un profil de base, rechercher, consulter les offres et formations, contacter selon les règles de la plateforme. |
| Professionnel Premium | Portfolio étendu, statistiques, outils de gestion des demandes et mise en avant facultative. |
| Organisation | Gestion d’équipe, publications multiples, suivi des candidatures et statistiques. |
| Revenus complémentaires | Annonces sponsorisées clairement identifiées, options marketplace et services aux entreprises. |

Principe recommandé : ne pas faire payer les apprenants pour consulter les formations ou candidater. Les frais et abonnements devront être transparents.

Paiements envisagés à terme : Mobile Money (par exemple Flooz et Mixx by Yas) et cartes bancaires, via un prestataire compatible et après étude des conditions, frais et obligations.

## 13. Découpage MVP et feuille de route

La recommandation produit est de construire un MVP réellement utilisable, de le tester à Lomé, puis d’ajouter progressivement les modules. Le lancement national complet dès la première version augmenterait fortement les coûts et les risques.

| Phase | Contenu | Résultat attendu |
|---|---|---|
| 0. Cadrage | Nom, identité, règles de vérification, catégories prioritaires, maquettes et validation des parcours. | Spécifications validées. |
| 1. Fondations | Dépôt, environnements, base, comptes, rôles, OTP, référentiels et back-office initial. | Utilisateurs capables de créer et gérer leur compte. |
| 2. Profils et recherche | Profils professionnels, compétences, portfolios, localités, filtres et recherche. | Un client trouve et contacte un professionnel. |
| 3. Services | Demandes, devis, statuts, messagerie de base, notifications et avis après interaction. | Mise en relation et suivi d’une prestation. |
| 4. Formation | Catalogue, formateurs, centres, inscriptions et suivi simple. | Un apprenant trouve et rejoint une formation. |
| 5. Emploi | Offres permanentes, missions, candidatures et gestion recruteur. | Un candidat postule et un recruteur traite sa candidature. |
| 6. Avancé | Vérification renforcée, vocal, IA, marketplace et paiements selon priorités. | Différenciation et monétisation progressives. |
| 7. Extension | Tests, sécurité, optimisation, déploiement et nouvelles villes. | Extension progressive au niveau national. |

## 14. Tests et critères de réception

### 14.1 Tests indispensables

- Tests unitaires des règles métier et des permissions.
- Tests d’intégration API/base de données.
- Tests de parcours complets : inscription, profil, recherche, demande, devis et clôture.
- Tests des rôles multiples et des accès aux documents privés.
- Tests responsive sur téléphone, tablette et ordinateur.
- Tests de sécurité de base : accès non autorisé, validation des entrées, limitation des tentatives et téléversement.
- Tests de sauvegarde et restauration avant ouverture publique.
- Tests utilisateurs avec un groupe pilote d’artisans, clients, apprenants et recruteurs.

### 14.2 Critères d’acceptation du MVP

- Un utilisateur peut s’inscrire, se connecter et gérer ses rôles.
- Un professionnel peut créer un profil, ajouter des compétences et publier des réalisations.
- Un client peut rechercher un professionnel et consulter les informations publiques.
- Un client peut publier une demande et un professionnel peut répondre par un devis.
- Les deux parties peuvent suivre les statuts et échanger dans le cadre prévu.
- Un administrateur peut gérer les catégories, métiers et signalements.
- Les documents privés ne sont accessibles qu’aux personnes autorisées.
- Les principales pages sont utilisables sur mobile et les erreurs sont gérées proprement.
- Aucune fonctionnalité présentée comme disponible ne doit être un simple bouton sans action réelle.

## 15. Déploiement et indicateurs

### 15.1 Stratégie de lancement

- Commencer par un pilote à Lomé avec un nombre maîtrisé de métiers et de quartiers.
- Recruter des professionnels et centres partenaires ; prévoir une assistance pour créer les profils.
- Observer les demandes réelles, les délais de réponse, les mises en relation et les retours utilisateurs.
- Étendre ensuite progressivement à Tsévié, Kpalimé, Atakpamé, Sokodé, Kara, Dapaong et aux autres localités.
- Prévoir un canal de support et une procédure de traitement des abus et litiges.

### 15.2 Indicateurs clés

- Nombre de professionnels inscrits et nombre de profils vérifiés par type de vérification.
- Nombre de demandes publiées, devis reçus et prestations terminées.
- Taux de réponse des professionnels et délai moyen de première réponse.
- Nombre de formations publiées, inscriptions et apprenants actifs.
- Nombre d’offres d’emploi, candidatures et missions pourvues.
- Taux de satisfaction et volume de signalements résolus.
- Utilisateurs actifs et rétention par zone et par catégorie de métier.

L’indicateur central doit être le nombre de mises en relation utiles et abouties, et non le seul nombre de comptes créés.

## 16. Risques et points à valider

| Risque / décision | Mesure ou décision attendue |
|---|---|
| Adoption par les artisans | Accompagnement terrain, inscription simple, interface légère et bénéfice concret dès le départ. |
| Faux profils et fausses qualifications | Vérification progressive, statuts précis, signalement et contrôle humain. |
| Faible connectivité | PWA légère, compression, sauvegarde des brouillons et reprise des opérations. |
| Confiance et litiges | Historique des échanges, avis liés à une interaction, règles de modération et support. |
| Coûts SMS et médias | Limiter les OTP, optimiser les médias, définir quotas et politique de stockage. |
| Paiements | Ne pas intégrer avant d’avoir validé prestataire, frais, remboursements et cadre réglementaire. |
| Nom et identité de marque | Nom définitif, disponibilité du domaine et vérification de marque à effectuer. |
| Validation des inscriptions | Choisir entre inscription libre avec vérification progressive, validation avant publication ou appui d’agents de terrain. |
| Périmètre du lancement | Confirmer le MVP et les métiers prioritaires du pilote de Lomé. |

## Annexe A — Décisions produit encore ouvertes

- Nom définitif de la plateforme : à choisir.
- Politique d’inscription des professionnels : libre avec vérification progressive, validation préalable ou accompagnement terrain.
- Liste des métiers prioritaires pour le pilote de Lomé.
- Prestataire OTP/SMS et solutions de stockage des médias.
- Politique de vérification des identités, diplômes, CFA et attestations.
- Politique de confidentialité, conservation et modération à faire valider.
- Modèle tarifaire et prestataire de paiement à déterminer après les premiers tests.

## Annexe B — Principe de réalisation

Le développement doit être organisé en phases indépendantes et testables. Chaque phase doit livrer des fonctionnalités opérationnelles, une documentation minimale, des tests et une démonstration. Les choix définitifs de nom, de périmètre MVP et de règles métier doivent être confirmés avant de demander à un outil de génération de code de construire l’ensemble du produit.
