# Rapport de phase 2 — Authentification, comptes et rôles

**Date :** 2026-10-31 · **Statut :** terminée, en attente de validation avant la phase 3.

## 1. Synthèse

| Élément | Résultat |
|---|---|
| Fondations de la phase 1 | Vérifiées avant de commencer : 3 conteneurs `healthy`, migrations cohérentes, 29 tests réussis |
| Base existante | **Préservée** : migrations non destructives (renommage de champ, ajouts) ; le super-administrateur déjà créé est intact |
| Backend | Opérationnel — inscription, connexion, session JWT, OTP, mots de passe, rôles, demandes, journal de sécurité |
| Frontend | Opérationnel — 7 pages demandées + page d'administration des demandes de rôle, gardes de routes, session automatique |
| Tests backend | **116 réussis** (Docker) ; ruff 0 erreur ; schéma OpenAPI valide sans avertissement |
| Tests frontend | **51 réussis**, 6 exécutions consécutives sur 6 ; TypeScript 0 erreur ; oxlint 0 avertissement ; build OK |
| Parcours navigateur réel | **Réussi** (Edge piloté via DevTools contre la pile Docker, détail § 6) |

## 2. Fonctionnalités réalisées

### Backend (`backend/apps/accounts`)
- **Modèles** : `User` enrichi (prénom, nom, `phone_verified`, `email_verified`, `created_at`, `updated_at`, `token_version`), `Role`, `UserRole`, `RoleRequest`, `PhoneVerification`, `SecurityLog`.
- **Inscription** avec le seul rôle `CLIENT`, contrôle du numéro (`phonenumbers`), de l'e-mail (unique, insensible à la casse), de la robustesse et de la confirmation du mot de passe, acceptation des conditions ; envoi du code de vérification.
- **Connexion** téléphone + mot de passe ; limitation par IP **et** verrouillage temporaire du numéro après 5 échecs.
- **Session** : access token 10 min (corps JSON), refresh 14 jours en **cookie httpOnly** (`SameSite=Strict`, chemin `/api/v1/auth/`), rotation, liste noire, **version de jeton** pour une révocation immédiate.
- **Déconnexion**, **déconnexion de tous les appareils**, **changement de mot de passe** (autres sessions révoquées), **réinitialisation par SMS** sans révéler l'existence d'un compte.
- **Vérification du téléphone** : code à 6 chiffres haché, 5 min, 5 essais, 60 s entre deux envois, 5 envois par heure, anciens codes invalidés.
- **Fournisseur SMS interchangeable** (`apps/core/sms.py`) : simulé en développement (aucun SMS envoyé, signalé à l'écran), désactivé par défaut ailleurs ; interdit en production.
- **Rôles** : 9 rôles créés par migration, commande idempotente `seed_roles`, trois modes d'attribution (libre, soumis à validation, administrateur uniquement), demandes avec unicité des demandes en attente, approbation et refus motivé, attribution/retrait par un administrateur (`ADMIN` réservé aux super-utilisateurs), désactivation de ses propres rôles libres, commande `assign_role`.
- **Permissions DRF réutilisables** : `HasRole.for_roles()`, `IsPlatformAdmin`, `CanManageRoleRequests`, `IsPhoneVerified`, `IsOwnerOrAdmin`, raccourcis.
- **Journal de sécurité** : 21 types d'événements, refus programmatique de toute donnée sensible ; chaque 403 d'un utilisateur connecté est journalisé.
- **Production** : démarrage refusé si SMS simulé, code de test exposé ou cookie non sécurisé (en plus des contrôles de phase 1).

### Frontend (`frontend/src/modules/auth`, `services/session.ts`)
- Pages : `/inscription`, `/connexion`, `/mot-de-passe-oublie`, `/reinitialiser-mot-de-passe`, `/verification-telephone`, `/mon-compte`, `/mon-espace`, et `/mon-espace/administration/demandes-de-role` (administrateurs).
- Téléphone avec indicatif pays (Togo par défaut), afficher/masquer le mot de passe, validation Zod en français, erreurs du serveur rattachées aux champs, indicateurs de chargement, messages de succès.
- Vérification : saisie du code, compte à rebours d'expiration et de renvoi, renvoi autorisé à l'échéance, encadré « Mode développement — aucun SMS n'a été envoyé » avec le code de test si autorisé.
- Espace utilisateur : bienvenue, nom, téléphone, statut de vérification, **sélecteur d'espace actif** par rôle, activation d'un rôle libre, demande motivée d'un rôle soumis à validation, suivi des demandes, désactivation d'un rôle, déconnexion. Les tableaux de bord métier sont annoncés comme « en cours de développement » (aucun outil fictif).
- Compte : informations personnelles, changement de mot de passe, déconnexion de tous les appareils.
- `ProtectedRoute`, `GuestRoute`, `RequireAccess` (écran 403), restauration de la session au chargement, renouvellement automatique sur 401, gestion de l'expiration (retour à la connexion avec message puis à la page demandée).
- En-tête et navigation mobile adaptés à l'état de connexion (« Profil » → espace personnel).
- Aucun jeton dans `localStorage` (seul un indicateur non secret de session).

## 3. Endpoints disponibles

Préfixe `/api/v1/auth/` — détail : [`authentication.md`](authentication.md) § 7 et [`roles-and-permissions.md`](roles-and-permissions.md) § 5.

| Groupe | Routes |
|---|---|
| Session | `register/`, `login/`, `refresh/`, `logout/`, `logout-all/` |
| Compte | `me/` (GET, PATCH), `change-password/`, `password-reset/request/`, `password-reset/confirm/` |
| Téléphone | `phone/status/`, `phone/send-otp/`, `phone/resend-otp/`, `phone/verify-otp/` |
| Rôles | `roles/`, `my-roles/`, `my-roles/{code}/deactivate/`, `role-requests/`, `role-requests/{id}/`, `role-requests/{id}/approve/`, `role-requests/{id}/reject/` |
| Administration | `users/{user_id}/roles/` (GET, POST), `users/{user_id}/roles/{code}/` (DELETE) |

## 4. Fichiers

### Créés
```
backend/
  conftest.py
  apps/core/sms.py, apps/core/signals.py
  apps/accounts/roles.py, exceptions.py, tokens.py, authentication.py, permissions.py,
               serializers.py, views.py, urls.py, schema.py
  apps/accounts/services/__init__.py, auth.py, otp.py, roles.py, security_log.py
  apps/accounts/management/commands/seed_roles.py, assign_role.py
  apps/accounts/migrations/0002_phase2_roles_otp_security.py, 0003_seed_roles.py
  apps/accounts/tests/test_registration.py, test_session.py, test_account.py,
                      test_phone_verification.py, test_password_reset.py, test_roles.py, test_security_log.py
frontend/src/
  services/session.ts, types/auth.ts, hooks/useCountdown.ts, components/ui/Form.tsx, layouts/RootLayout.tsx
  modules/auth/api.ts, AuthContext.tsx, authContextValue.ts, useAuth.ts, RouteGuards.tsx, schemas.ts,
               phone.ts, formErrors.ts, roleSpaces.ts
  modules/auth/components/AuthCard.tsx, PhoneField.tsx, SmsDeliveryNotice.tsx, RoleRequestPanel.tsx
  modules/auth/pages/LoginPage.tsx, RegisterPage.tsx, PhoneVerificationPage.tsx, ForgotPasswordPage.tsx,
                     ResetPasswordPage.tsx, DashboardPage.tsx, AccountPage.tsx, RoleRequestsAdminPage.tsx
  modules/auth/session.test.tsx, pages/LoginPage.test.tsx, pages/RegisterPage.test.tsx,
               pages/PhoneVerificationPage.test.tsx, pages/flows.test.tsx
  test/authFixtures.ts
docs/authentication.md, roles-and-permissions.md, security.md, phase-2.md
```

### Modifiés
| Fichier | Modification |
|---|---|
| `backend/requirements/base.txt` | + `djangorestframework-simplejwt==5.5.1`, `phonenumberslite==9.0.42` |
| `backend/config/settings/base.py` | JWT, cookie, CORS avec identifiants, SMS, OTP, verrouillage, limites par endpoint, authentification JWT par défaut |
| `backend/config/settings/{development,production,test}.py` | Fournisseur simulé en dev ; refus des configurations non sûres en production ; réglages de test |
| `backend/config/urls.py` | Routes `/api/v1/auth/` |
| `backend/apps/core/exceptions.py` | Codes/messages métier conservés, `token_not_valid`, signal `access_denied` |
| `backend/apps/accounts/models.py, managers.py, validators.py, admin.py, apps.py` | Modèles phase 2, validation `phonenumbers`, administration en lecture seule, journalisation des 403 |
| `backend/apps/core/tests/test_settings.py` | Contrôles de production étendus (SMS, code de test, cookie) |
| `backend/pyproject.toml` | `--ds=config.settings.test` (voir § 7) |
| `frontend/src/services/api.ts` | Jeton, `withCredentials`, `X-Requested-With`, renouvellement automatique |
| `frontend/src/routes/{paths.ts,routes.tsx}` | Nouvelles pages, gardes ; pages « bientôt disponible » de connexion/inscription/profil retirées |
| `frontend/src/components/common/{SiteHeader,MobileBottomNav}.tsx` | État de connexion |
| `frontend/src/test/{fakeApi.ts,renderApp.tsx,setup.ts}`, `vite.config.ts` | Simulation par méthode HTTP, client de session, délais et parallélisme des tests |
| `.env.example`, `.env` (local) | Variables d'authentification, SMS, OTP, limites |
| `README.md`, `docs/{api,database,roadmap,decisions-techniques}.md` | Mise à jour phase 2 (DT-42 à DT-55) |

Aucun fichier supprimé. La page d'accueil n'a pas été modifiée (seul l'en-tête commun affiche désormais l'état de connexion).

## 5. Migrations

| Migration | Contenu |
|---|---|
| `accounts.0002_phase2_roles_otp_security` | `RenameField is_phone_verified → phone_verified` (aucune perte), ajouts de champs avec valeurs par défaut, création de `Role`, `UserRole`, `RoleRequest`, `PhoneVerification`, `SecurityLog` |
| `accounts.0003_seed_roles` | Création idempotente des 9 rôles ; `created_at = date_joined` pour les comptes existants |
| `token_blacklist.0001…0013` | Tables de la liste noire des jetons (simplejwt) |

Appliquées sur la base existante sans réinitialisation ; vérifié : super-utilisateur intact (`created_at == date_joined`), `seed_roles` → « 0 créé, 9 au total ».

## 6. Tests exécutés et résultats réels

### Backend — `docker compose exec backend pytest` : **116 passed**

| Fichier | Tests | Exigences couvertes (numérotation du prompt) |
|---|---|---|
| `test_registration.py` | 14 | 1 inscription valide, 2 numéro déjà utilisé, 3 données invalides (8 cas), seul rôle CLIENT, aucun privilège injectable, e-mail, SMS indisponible |
| `test_session.py` | 16 | 4 connexion valide, 5 mauvais mot de passe, 6 route privée sans authentification, 7 avec authentification, 18 révocation à la déconnexion, rotation et rejeu refusé, en-tête CSRF, déconnexion globale, compte désactivé, verrouillage, limite par IP |
| `test_account.py` | 9 | 8 informations du compte (sans secret), 9 modification autorisée uniquement, 10 changement de mot de passe (4 cas d'erreur) |
| `test_phone_verification.py` | 15 | 11 demande de code, 12 code valide (usage unique), 13 code expiré, 14 tentatives dépassées, délai de renvoi, quota horaire, invalidation des anciens codes, stockage haché, 503 sans fournisseur |
| `test_password_reset.py` | 5 | Réponse identique compte existant / inconnu, parcours complet, code faux, erreurs identiques |
| `test_roles.py` | 22 | 15 rôle public, 16 ADMIN/MODERATOR/VERIFICATION_AGENT refusés, 17 endpoints administrateur refusés (6 routes), approbation, refus motivé, doublons, super-utilisateur seul pour ADMIN, désactivation |
| `test_security_log.py` | 3 | Aucun mot de passe, code ou jeton dans le journal ; clés sensibles refusées ; 403 journalisés |
| Phase 1 (`core`, `test_user_model`) | 32 | Santé, base, erreurs, documentation, réglages de production (8 au lieu de 5) |

Également : `ruff check` (0 erreur), `ruff format --check` (63 fichiers conformes), `makemigrations --check` (aucune migration manquante), `spectacular --validate --fail-on-warn` (schéma valide).
Hors Docker (environnement virtuel Windows) : **116 passed** également (§ 6 bis).

### Frontend — `npm test` : **51 passed** (10 fichiers), 6 exécutions consécutives réussies

| Fichier | Tests | Couverture |
|---|---|---|
| `LoginPage.test.tsx` | 9 | Formulaire, validation sans appel serveur, afficher/masquer, connexion (numéro E.164, aucun jeton stocké), identifiants incorrects (sans renouvellement), verrouillage, redirection vers la page demandée, utilisateur connecté renvoyé vers son espace, accès refusé (403) |
| `RegisterPage.test.tsx` | 4 | Champs, messages de validation, création + mode développement signalé, erreurs serveur sur les champs |
| `PhoneVerificationPage.test.tsx` | 3 | Envoi, comptes à rebours, validation, code mal formé, erreur serveur |
| `session.test.tsx` | 8 | Restauration de session, visiteur sans appel, échec de restauration, renouvellement + rejeu, **session expirée**, **déconnexion** (révocation + protection), affichage des rôles et des espaces, activation d'un rôle |
| `flows.test.tsx` | 2 | Mot de passe oublié complet, approbation d'une demande par un administrateur |
| Phase 1 (5 fichiers) | 25 | Accueil, navigation, 404, état du système, diagnostic, client HTTP |

Également : `tsc -b` (0 erreur), `oxlint` (0 avertissement), `npm run build` (JS initial **189 Ko gzip**, budget 200 Ko).

### Parcours dans un vrai navigateur (Edge headless + protocole DevTools, pile Docker réelle)

| Étape | Résultat |
|---|---|
| Inscription par le formulaire → page de vérification | ✔ |
| « Mode développement — aucun SMS n'a été envoyé » + code de test affiché | ✔ |
| Saisie du code → numéro vérifié par le backend | ✔ |
| Espace utilisateur, activation du rôle Apprenant | ✔ |
| Aucun jeton lisible par JavaScript (`localStorage` = indicateur seul, `document.cookie` vide) | ✔ |
| **Rechargement de la page → session restaurée** par le cookie httpOnly (CORS + SameSite entre les ports 5173 et 8010) | ✔ |
| Déconnexion → connexion avec message ; page privée ensuite inaccessible | ✔ |
| Mauvais mot de passe → message clair ; reconnexion → retour à `/mon-espace` | ✔ |
| Journal de sécurité du compte de test | `ROLE_GRANTED, REGISTERED, OTP_SENT, PHONE_VERIFIED, ROLE_REQUESTED, ROLE_GRANTED, LOGOUT, LOGIN_SUCCEEDED` |

Parcours API (curl, cookies réels) : cookie `HttpOnly` sur `/api/v1/auth/`, refresh refusé sans en-tête, ADMIN refusé, PROFESSIONAL auto-approuvé, refresh refusé après déconnexion, **code OTP absent des journaux du conteneur**. Comptes de test supprimés après vérification.

## 6 bis. Exécution hors Docker (Windows)

Environnement virtuel Windows (`backend\.venv`, Python 3.12), base PostGIS du conteneur sur `localhost:5440` :
`pip install -r requirements\development.txt` puis `python -m pytest` → **116 passed** (67,9 s), y compris les
contrôles `check --deploy` de production lancés en sous-processus.

## 7. Difficultés rencontrées et corrections

| Difficulté | Cause | Correction |
|---|---|---|
| Les tests ne tournaient pas avec `config.settings.test` (déjà en phase 1) | La variable `DJANGO_SETTINGS_MODULE=development` du conteneur est prioritaire sur `pyproject.toml` pour pytest-django | Option `--ds=config.settings.test` (prioritaire). Les 29 tests de phase 1 étaient réels mais exécutés avec les réglages de développement (pytest-django force tout de même `DEBUG=False`) |
| Fuite d'information à la réinitialisation | Un champ `delivery` présent seulement si le compte existait | Réponse rendue strictement identique ; test d'égalité des champs |
| Énumération via la robustesse du mot de passe | Le contrôle se faisait après la recherche du compte | Contrôle déplacé avant la recherche ; test d'égalité des erreurs |
| Avertissements OpenAPI faisant échouer `check --deploy` | Authentification JWT personnalisée inconnue de drf-spectacular | Extension `VersionedJWTScheme` + `swagger_fake_view` |
| Redirections concurrentes (connexion, inscription, déconnexion) | `GuestRoute`/`ProtectedRoute` et le contexte redirigeaient en même temps | Un seul responsable par redirection (DT-53) |
| Champ téléphone débordant de la carte | Deux éléments `w-full` dans une rangée flex | Largeur fixe de l'indicatif, `min-w-0` pour le numéro ; indicatif affiché en premier |
| Tests frontend instables (≈ 1 échec sur 5) | Dépassements de délai sous charge (8 processus jsdom + Docker) | `maxWorkers: 2`, attentes de 3 s ; 6/6 ensuite. Contrepartie : suite plus lente (≈ 2 min) |
| Docker Desktop arrêté puis relancé (phase 1) | — | Conteneurs repartis seuls (`restart: unless-stopped`) |

## 8. Non réalisé ou partiel (à valider)

| Élément | Situation |
|---|---|
| Fournisseur SMS réel | **Non configuré** : la vérification ne fonctionne qu'en mode simulé (décision D-04) |
| Conditions d'utilisation et politique de confidentialité | La case est obligatoire mais les textes n'existent pas encore (page « en cours de rédaction ») ; à rédiger avant toute ouverture publique |
| Changement de numéro de téléphone | Non implémenté (nécessite une double vérification) |
| Vérification de l'adresse e-mail | Champ présent, envoi d'e-mails non implémenté |
| Préférences (langue, notifications, confidentialité) | Reportées (aucune notification n'existe encore) |
| Suspension avec motif / anonymisation | `is_active` sert de suspension (via l'admin Django) ; statut détaillé et anonymisation à faire avec le back-office (phase 7) |
| `AuditLog`, `PlatformSetting` | Reportés en phase 3 avec les référentiels |
| Limitation de débit multi-processus | Cache mémoire par processus jusqu'à l'ajout de Redis (phase 3) ; le verrouillage par numéro, lui, est déjà partagé (base de données) |

## 9. Variables d'environnement à configurer

Nouvelles variables (toutes dans `.env.example`, sans valeur secrète) : `JWT_SIGNING_KEY`, `JWT_ACCESS_TOKEN_LIFETIME_MINUTES`, `JWT_REFRESH_TOKEN_LIFETIME_DAYS`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_DOMAIN`, `LOGIN_MAX_FAILURES`, `LOGIN_LOCKOUT_MINUTES`, `SMS_BACKEND`, `SMS_SENDER_NAME`, `OTP_TTL_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_COOLDOWN_SECONDS`, `OTP_MAX_SENDS_PER_HOUR`, `OTP_DEV_EXPOSE_CODE`, `THROTTLE_LOGIN_RATE`, `THROTTLE_REGISTER_RATE`, `THROTTLE_OTP_RATE`, `THROTTLE_PASSWORD_RESET_RATE`, `THROTTLE_ROLE_REQUEST_RATE`.

En production, obligatoirement : `AUTH_COOKIE_SECURE=True`, `OTP_DEV_EXPOSE_CODE=False`, `SMS_BACKEND` ≠ simulé.

## 10. Limites du mode développement

- **Aucun SMS n'est envoyé.** Le code de test est affiché à l'écran et renvoyé par l'API (`dev_code`) : pratique pour tester, mais **cela révèle aussi l'existence d'un compte** lors d'une demande de réinitialisation (le code n'est renvoyé que si le compte existe). Ce comportement est impossible en production (démarrage refusé).
- Cookies sans HTTPS (`AUTH_COOKIE_SECURE=False`).
- Limitation de débit propre à chaque processus.
- Serveurs de développement (`runserver`, Vite) non destinés à la production.

## 11. Prochaine étape

Phase 3 — profils professionnels, référentiels (catégories, métiers, compétences, localités), portfolios et recherche ; ajout de Redis, Celery, MinIO et GeoDjango ; `AuditLog` et `PlatformSetting`. Décisions utiles : **D-11** (source des localités), **D-17** (métiers prioritaires), **D-08** (précision de la localisation publique), **D-10** (vidéos).
