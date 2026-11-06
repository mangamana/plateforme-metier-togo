# Sécurité

> État au terme de la phase 2. Ce document décrit les mesures **réellement en place** et celles qui restent à faire. Il complète `authentication.md` et `roles-and-permissions.md`.

## 1. Mesures en place

| Domaine | Mesure | Où | Vérifiée par |
|---|---|---|---|
| Mots de passe | Hachage Argon2 ; jamais stockés ni journalisés en clair ; validateurs Django | `config/settings/base.py` | `test_registration`, `test_security_log` |
| Contrôle d'accès | `IsAuthenticated` par défaut sur toute l'API ; permissions par rôle ; objets d'autrui → 404 | `apps/accounts/permissions.py` | `test_roles`, `test_session` |
| Rôles sensibles | `ADMIN`, `MODERATOR`, `VERIFICATION_AGENT` jamais demandables ; `ADMIN` attribuable par un super-utilisateur seulement | `services/roles.py` | `test_roles` |
| Jetons | Access 10 min en mémoire ; refresh httpOnly avec rotation, liste noire et version de jeton | `tokens.py`, `authentication.py` | `test_session`, `test_account` |
| CSRF | Cookie `SameSite=Strict`, chemin restreint, en-tête `X-Requested-With` exigé sur `refresh/` et `logout/` ; reste de l'API en `Authorization: Bearer` | `views.py` | `test_refresh_requires_csrf_header` |
| CORS | Origines explicites (`CORS_ALLOWED_ORIGINS`), `CORS_ALLOW_CREDENTIALS=True` limité à ces origines | `settings/base.py` | vérification manuelle (phase 1 et 2) |
| Force brute — connexion | 10 essais/min/IP **et** verrouillage du numéro après 5 échecs en 15 min (même avec le bon mot de passe ensuite) | `services/auth.py` | `test_repeated_failures_lock…`, `test_login_is_rate_limited_per_ip` |
| Force brute — OTP | 5 essais par code, 60 s entre deux envois, 5 envois/h/numéro, 20 requêtes/h/IP | `services/otp.py` | `test_phone_verification` |
| Énumération de comptes | Connexion : même message pour numéro inconnu et mauvais mot de passe. Réinitialisation : réponse identique (mêmes champs, mêmes valeurs) ; erreurs de confirmation identiques | `services/auth.py` | `test_password_reset`, `test_session` |
| Codes OTP | Générés avec `secrets`, empreinte HMAC-SHA256 salée, comparaison en temps constant, usage unique, jamais journalisés | `services/otp.py` | `test_send_otp`, `test_security_log` |
| SMS | Fournisseur simulé interdit en production ; aucun SMS prétendu envoyé sans fournisseur réel | `core/sms.py`, `settings/production.py` | `test_production_refuses_unsafe_configuration` |
| Validation des entrées | Serializers stricts (téléphone `phonenumbers`, e-mail, longueurs maximales, code à 6 chiffres) ; seuls les champs autorisés sont modifiables (`me/`) | `serializers.py` | `test_profile_update_cannot_change…` |
| Injections SQL | ORM Django exclusivement, aucune requête SQL construite par concaténation | — | revue de code |
| XSS | React échappe les contenus ; aucun `dangerouslySetInnerHTML` ; l'API renvoie du texte brut | frontend | revue de code |
| Redirection ouverte | Après connexion, seule une destination interne (`/…`, pas `//…`) est acceptée | `LoginPage.tsx` | revue de code |
| Erreurs | Format unique `{code, message}` ; erreurs inattendues sans détail technique | `apps/core/exceptions.py` | `test_errors` |
| Journal de sécurité | `SecurityLog` en ajout seul (lecture seule dans l'admin) : connexions, échecs, verrouillages, déconnexions, mots de passe, OTP, rôles, accès refusés. Refus en code de toute clé sensible (`password`, `code`, `token`…) | `services/security_log.py` | `test_security_log` |
| Production | Démarrage refusé si : `DEBUG=True`, `ALLOWED_HOSTS` vide, clé secrète faible, SMS simulé, `OTP_DEV_EXPOSE_CODE=True`, cookie non `Secure` ; HSTS, cookies sécurisés, `nosniff`, `X-Frame-Options: DENY` | `settings/production.py` | `test_settings` (`check --deploy` sans avertissement) |
| Secrets | Uniquement dans `.env` (ignoré par Git) ; `.env.example` sans valeur réelle ; `JWT_SIGNING_KEY` séparable de `DJANGO_SECRET_KEY` | racine | revue `git status` |

## 2. Données personnelles exposées par l'API

| Donnée | Visible par |
|---|---|
| Téléphone, e-mail, statut de vérification, rôles | L'utilisateur lui-même (`me/`) ; les administrateurs (demandes de rôle) |
| Demande de rôle (nom, téléphone, motivation) | Le demandeur et les administrateurs |
| Journal de sécurité, codes de vérification | Administration Django (`is_staff`), lecture seule ; jamais via l'API publique |

Aucun endpoint de la phase 2 ne permet à un utilisateur de consulter les données d'un autre (testé : demande d'autrui → 404, `scope=all` → 403).

## 3. Limites connues et actions à prévoir

| Sujet | Situation | Échéance |
|---|---|---|
| Limitation de débit | Compteurs DRF en cache mémoire **par processus** (correct avec un seul processus en développement) ; le verrouillage par numéro, lui, repose sur la base et fonctionne avec plusieurs processus | Cache Redis partagé en phase 3 (ajout de Redis) |
| Adresse IP | `REMOTE_ADDR` uniquement ; derrière un proxy, toutes les requêtes auraient l'IP du proxy | Configurer un proxy de confiance (`X-Forwarded-For`) en phase 9 |
| Fournisseur SMS | Aucun fournisseur réel : la vérification ne fonctionne qu'en mode simulé | Décision D-04 |
| Conditions d'utilisation / confidentialité | La case est obligatoire mais les textes ne sont pas encore rédigés (page « en cours de rédaction ») | Avant toute ouverture au public (avis juridique) |
| Purge des données | `PhoneVerification` et `SecurityLog` s'accumulent | Tâche de purge planifiée (Celery beat, phase 3) : OTP > 30 j, journal selon la politique de conservation |
| CSP | Pas encore d'en-tête Content-Security-Policy | Avec Nginx en production (phase 9) |
| Changement de numéro, vérification e-mail | Non implémentés | Phase ultérieure |
| Double authentification administrateurs | Non implémentée | À étudier avant la mise en production |
| Audit complet (`AuditLog` des actions d'administration) | Le journal de sécurité couvre les rôles ; l'audit des référentiels viendra avec eux | Phases 3 et 7 |

## 4. Signaler une vulnérabilité

Tant que le projet n'est pas public, signaler directement au responsable technique. Ne jamais publier de détails exploitables dans un ticket public.
