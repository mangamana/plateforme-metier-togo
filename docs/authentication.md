# Authentification

> Phase 2 — état réel du code (`backend/apps/accounts`, `frontend/src/modules/auth`, `frontend/src/services/session.ts`).

## 1. Principes

| Élément | Choix |
|---|---|
| Identifiant de connexion | Numéro de téléphone au format international E.164 (`+22890123456`) ; l'e-mail est facultatif |
| Validation des numéros | Bibliothèque `phonenumbers` (plans de numérotation officiels) ; une saisie sans indicatif est interprétée comme togolaise |
| Mots de passe | Hachage **Argon2** ; validateurs Django : 8 caractères minimum, pas uniquement des chiffres, pas un mot de passe courant, pas trop proche des informations du compte |
| Jetons | JWT (djangorestframework-simplejwt) : **access** de 10 min + **refresh** de 14 jours |
| Stockage côté navigateur | Access token **en mémoire uniquement** ; refresh token dans un **cookie httpOnly** (illisible par JavaScript) |
| Révocation | Liste noire des refresh tokens + **version de jeton** par utilisateur (claim `tv`) |
| Vérification du téléphone | Code à 6 chiffres envoyé par SMS via un fournisseur interchangeable |

## 2. Cycle de vie d'une session

```mermaid
sequenceDiagram
    participant N as Navigateur (React)
    participant A as API /api/v1/auth
    participant S as Fournisseur SMS

    N->>A: POST register/ (téléphone, mot de passe, conditions)
    A->>A: crée le compte, rôle CLIENT, journal REGISTERED
    A->>S: code OTP (fournisseur simulé en développement)
    A-->>N: 201 {access, user, otp} + Set-Cookie pmt_refresh (httpOnly)
    N->>A: POST phone/verify-otp/ (Authorization: Bearer access)
    A-->>N: 200 user (phone_verified = true)
    Note over N: 10 min plus tard, l'access token expire
    N->>A: GET me/ → 401 token_not_valid
    N->>A: POST refresh/ (cookie + X-Requested-With)
    A->>A: vérifie, met l'ancien refresh en liste noire, émet une nouvelle paire
    A-->>N: 200 {access} + nouveau cookie
    N->>A: GET me/ (rejouée automatiquement)
    N->>A: POST logout/ (cookie)
    A-->>N: 204 + suppression du cookie (refresh en liste noire)
```

### Côté frontend

- `src/services/session.ts` : access token en mémoire, renouvellement **unique et partagé** (plusieurs requêtes 401 simultanées ne déclenchent qu'un seul `refresh/`, car un refresh token ne sert qu'une fois).
- `src/services/api.ts` : ajoute `Authorization: Bearer …` ; sur une 401 `token_not_valid` / `not_authenticated`, renouvelle puis rejoue la requête **une seule fois**. Si le renouvellement échoue, la session est déclarée expirée.
- `localStorage` ne contient qu'un indicateur sans valeur secrète (`pmt_session_hint = "1"`) qui évite d'appeler `refresh/` pour un visiteur n'ayant jamais ouvert de session. Aucun jeton n'y est écrit (vérifié par les tests et par le parcours navigateur).
- `AuthProvider` restaure la session au chargement (`refresh/`), expose `login`, `register`, `logout`, `applySession`.
- `ProtectedRoute` : visiteur → `/connexion` (page demandée mémorisée, puis retour après connexion). C'est aussi le seul point de redirection après une déconnexion (« Vous avez été déconnecté ») ou une expiration (« Votre session a expiré »).
- `GuestRoute` : un utilisateur déjà connecté en arrivant sur `/connexion` ou `/inscription` est renvoyé vers `/mon-espace`.
- `RequireAccess` : page réservée (ex. administration) → écran « Accès refusé » (403). Purement ergonomique : l'API refuse de toute façon.
- La redirection après connexion n'accepte qu'un chemin interne (`/…`, pas `//…`) : pas de redirection ouverte.

## 3. Cookie du refresh token

| Attribut | Valeur | Raison |
|---|---|---|
| `HttpOnly` | oui | Inaccessible à JavaScript (une faille XSS ne peut pas le lire) |
| `Path` | `/api/v1/auth/` | Envoyé uniquement aux endpoints d'authentification |
| `SameSite` | `Strict` (`AUTH_COOKIE_SAMESITE`) | Jamais envoyé depuis un autre site. `localhost:5173` → `localhost:8010` est le même site (le port n'entre pas en compte) |
| `Secure` | `False` en développement, **obligatoire** en production | Le démarrage en production échoue si `AUTH_COOKIE_SECURE=False` |
| `Max-Age` | durée du refresh token | |

**Protection CSRF** : `refresh/` et `logout/` lisent le cookie ; ils exigent en plus l'en-tête `X-Requested-With: XMLHttpRequest`. Un site tiers ne peut pas ajouter cet en-tête sans une autorisation CORS (`CORS_ALLOWED_ORIGINS`). Les autres endpoints utilisent l'en-tête `Authorization`, que le navigateur n'ajoute jamais automatiquement.

## 4. Révocation et version de jeton

`User.token_version` est copié dans chaque jeton (claim `tv`). `VersionedJWTAuthentication` refuse un jeton dont la version diffère. La version est incrémentée par :

| Action | Effet |
|---|---|
| Changement de mot de passe | Autres appareils déconnectés immédiatement ; la session courante reçoit une nouvelle paire de jetons |
| Réinitialisation du mot de passe | Toutes les sessions révoquées |
| « Se déconnecter de tous les appareils » | Toutes les sessions révoquées |

Un compte désactivé (`is_active=False`) est refusé à chaque requête et ne peut plus renouveler sa session. Un refresh token déjà utilisé (rotation) ou révoqué est refusé (`session_expired`).

## 5. Codes de vérification (OTP)

| Règle | Valeur par défaut | Variable |
|---|---|---|
| Longueur | 6 chiffres (`secrets`) | — |
| Validité | 5 min | `OTP_TTL_SECONDS` |
| Essais par code | 5, puis le code est invalidé | `OTP_MAX_ATTEMPTS` |
| Délai entre deux envois | 60 s | `OTP_RESEND_COOLDOWN_SECONDS` |
| Envois par numéro et par heure | 5 | `OTP_MAX_SENDS_PER_HOUR` |
| Stockage | Empreinte HMAC-SHA256 salée (`PhoneVerification.code_hash`), jamais le code | — |
| Nouveau code | Invalide les codes précédents du même usage | — |

Usages : `PHONE_VERIFICATION` (compte connecté) et `PASSWORD_RESET` (sans connexion).
Un code n'est jamais écrit dans les journaux (applicatifs ou de sécurité). Si l'envoi échoue, le code est supprimé et ne bloque pas un nouvel essai.

## 6. Fournisseur SMS

`SMS_BACKEND` désigne une classe de `apps/core/sms.py` :

| Fournisseur | Usage | Comportement |
|---|---|---|
| `apps.core.sms.SimulatedSmsBackend` | Développement, tests | **Aucun SMS envoyé.** Message conservé en mémoire (boîte d'envoi de test). La réponse API indique `"delivery": "simulated"` et l'interface affiche « Mode développement — aucun SMS n'a été envoyé ». **Interdit en production** (démarrage refusé). |
| `apps.core.sms.DisabledSmsBackend` | Défaut hors développement | Tout envoi échoue explicitement (`503 sms_unavailable`) |
| *(à venir)* fournisseur réel | Production | Sous-classe de `BaseSmsBackend` à écrire après la décision **D-04** |

**Code de test en développement** : avec le fournisseur simulé **et** `OTP_DEV_EXPOSE_CODE=True`, la réponse API contient `dev_code` et l'interface l'affiche dans un encadré « Mode développement ». En production, `OTP_DEV_EXPOSE_CODE=True` empêche le démarrage.

### Ajouter un fournisseur réel

```python
# apps/core/sms.py (ou un module dédié)
class MonFournisseurSmsBackend(BaseSmsBackend):
    name = "mon_fournisseur"

    def send(self, to: str, body: str) -> SmsResult:
        # appel HTTP au prestataire ; lever SmsUnavailableError en cas d'échec
        ...
        return SmsResult(provider=self.name, simulated=False, provider_message_id=...)
```

Puis `SMS_BACKEND=apps.core.sms.MonFournisseurSmsBackend` et les identifiants du prestataire en variables d'environnement. Ne déclarer le fournisseur opérationnel qu'après un envoi réel testé.

## 7. Endpoints

Préfixe : `/api/v1/auth/`. Documentation interactive : `/api/v1/docs/`.

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `register/` | public, 10/h/IP | Création du compte (rôle CLIENT seul), envoi du code, ouverture de session |
| POST | `login/` | public, 10/min/IP + verrouillage par numéro | Connexion téléphone + mot de passe |
| POST | `refresh/` | cookie + `X-Requested-With` | Renouvellement avec rotation |
| POST | `logout/` | cookie + `X-Requested-With` | Révocation du refresh token ; fonctionne avec un access expiré |
| POST | `logout-all/` | connecté | Révocation de toutes les sessions |
| GET / PATCH | `me/` | connecté | Compte courant ; modification de prénom, nom, nom d'affichage, e-mail uniquement |
| POST | `change-password/` | connecté | Mot de passe actuel + nouveau + confirmation |
| POST | `password-reset/request/` | public, 10/h/IP | Réponse identique que le compte existe ou non |
| POST | `password-reset/confirm/` | public, 10/h/IP | Code + nouveau mot de passe ; marque aussi le téléphone comme vérifié |
| GET | `phone/status/` | connecté | Vérifié ? code actif ? délai avant renvoi |
| POST | `phone/send-otp/` | connecté, 20/h/IP | Envoi d'un code |
| POST | `phone/resend-otp/` | connecté, 20/h/IP | Renvoi (après le délai ; exige un code précédent) |
| POST | `phone/verify-otp/` | connecté | Validation du code |
| GET | `roles/`, `my-roles/`, `role-requests/`… | voir `roles-and-permissions.md` | |

### Codes d'erreur propres à l'authentification

| HTTP | `code` | Signification |
|---|---|---|
| 401 | `invalid_credentials` | Numéro ou mot de passe incorrect (message identique si le compte n'existe pas) |
| 401 | `token_not_valid` | Access token expiré, falsifié ou révoqué → le frontend renouvelle |
| 401 | `session_expired` | Refresh token absent, expiré, réutilisé ou révoqué |
| 403 | `csrf_header_missing` | En-tête `X-Requested-With` absent sur `refresh/` ou `logout/` |
| 403 | `phone_not_verified` | Action nécessitant un téléphone vérifié |
| 429 | `account_locked` | Trop d'échecs de connexion sur ce numéro (+ `Retry-After`) |
| 429 | `otp_rate_limited` | Délai de renvoi ou quota horaire atteint (+ `Retry-After`) |
| 429 | `rate_limited` | Limite par adresse IP |
| 400 | `otp_invalid`, `otp_expired`, `otp_attempts_exceeded`, `otp_not_found` | Erreurs de code |
| 503 | `sms_unavailable` | Aucun fournisseur SMS en état d'envoyer |

## 8. Points d'attention

- **Numéro déjà inscrit** : l'inscription répond « Un compte existe déjà avec ce numéro » (exigence fonctionnelle). Cela révèle l'existence d'un compte ; le risque est limité par la limitation à 10 inscriptions par heure et par IP. La connexion et la réinitialisation, elles, ne révèlent rien.
- **Numéro inscrit par un tiers** : un compte reste « non vérifié » tant que le code n'a pas été saisi. Le vrai titulaire du numéro peut en reprendre le contrôle par « Mot de passe oublié » (le SMS arrive sur son téléphone) : toutes les sessions de l'autre personne sont alors révoquées.
- **Changement de numéro** : non disponible en phase 2 (nécessite une double vérification). À faire via l'administration en attendant.
- **Vérification de l'e-mail** : le champ `email_verified` existe ; l'envoi d'e-mails de vérification n'est pas encore implémenté.
