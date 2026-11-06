# Rôles et permissions

> Phase 2 — état réel du code (`backend/apps/accounts/roles.py`, `permissions.py`, `services/roles.py`).

## 1. Principes

1. Un compte peut **cumuler plusieurs rôles** (ex. client + professionnel + formateur + apprenant).
2. Les permissions sont **toujours vérifiées par le backend**. Le frontend masque ou affiche des éléments pour le confort de l'utilisateur, jamais pour la sécurité.
3. Toute attribution, tout retrait et toute décision sont inscrits au **journal de sécurité** (`SecurityLog`) avec l'auteur.
4. L'inscription publique n'attribue **que le rôle CLIENT** ; aucun champ envoyé à l'inscription ne peut ajouter un rôle ou un privilège (testé).

## 2. Référentiel des rôles

Les codes sont stables (utilisés par le code et le frontend). Libellés, descriptions, ordre et activation restent modifiables dans l'administration Django ; un rôle désactivé n'est plus demandable et n'accorde plus de droits.

| Code | Libellé | Mode d'attribution |
|---|---|---|
| `CLIENT` | Client | Activation libre — attribué automatiquement à l'inscription, non désactivable par l'utilisateur |
| `PROFESSIONAL` | Professionnel / artisan | Activation libre |
| `TRAINER` | Formateur indépendant | Activation libre |
| `LEARNER` | Apprenant | Activation libre |
| `TRAINING_CENTER` | Centre de formation | **Soumis à validation** (téléphone vérifié requis) |
| `RECRUITER` | Entreprise / recruteur | **Soumis à validation** (téléphone vérifié requis) |
| `VERIFICATION_AGENT` | Agent de vérification | **Administrateur uniquement** — jamais demandable |
| `MODERATOR` | Modérateur | **Administrateur uniquement** — jamais demandable |
| `ADMIN` | Administrateur | **Super-utilisateur uniquement** — jamais demandable |

> `TRAINING_CENTER` et `RECRUITER` sont des rôles individuels soumis à validation en phase 2. Les **organisations** (structure, membres, rôles internes) arriveront en phases 5 et 6 ; ces rôles serviront alors à autoriser la création d'une organisation (`docs/decisions-techniques.md`, DT-43).

### Modes d'attribution

| Mode | Demande par l'utilisateur | Effet |
|---|---|---|
| `SELF_SERVICE` | Oui | Demande créée **et approuvée automatiquement** (`auto_approved = true`), rôle activé immédiatement |
| `REQUIRES_APPROVAL` | Oui (téléphone vérifié) | Demande `PENDING` ; un administrateur approuve ou refuse (motif obligatoire) |
| `ADMIN_ONLY` | **Non** (403 `role_not_requestable`, tentative journalisée) | Attribution par un administrateur ; `ADMIN` par un super-utilisateur |

## 3. Modèle de données

```mermaid
erDiagram
    USER ||--o{ USER_ROLE : possède
    ROLE ||--o{ USER_ROLE : "attribué via"
    USER ||--o{ ROLE_REQUEST : demande
    ROLE ||--o{ ROLE_REQUEST : concerne
    USER ||--o{ SECURITY_LOG : concerne
```

- `Role` : `code` (unique), `name`, `description`, `assignment_policy`, `is_active`, `display_order`, `created_at`.
- `UserRole` : `user`, `role`, `status` (`ACTIVE` / `REVOKED`), `granted_by`, `granted_at`, `revoked_by`, `revoked_at`, `note` ; unique (`user`, `role`). Un rôle retiré puis réattribué réutilise la même ligne ; l'historique complet est dans le journal de sécurité.
- `RoleRequest` : `user`, `requested_role`, `status` (`PENDING` / `APPROVED` / `REJECTED`), `reason`, `review_note`, `auto_approved`, `reviewed_by`, `reviewed_at`, `created_at` ; **une seule demande en attente par utilisateur et par rôle** (contrainte unique conditionnelle en base).

## 4. Permissions DRF réutilisables (`apps/accounts/permissions.py`)

| Classe | Autorise |
|---|---|
| `IsAuthenticated` (DRF, **par défaut sur toute l'API**) | Utilisateur authentifié et actif |
| `HasRole.for_roles("PROFESSIONAL", …)` | Au moins un des rôles actifs indiqués |
| `IsPlatformAdmin` | Rôle `ADMIN` actif **ou** super-utilisateur |
| `CanManageRoleRequests` | Examen des demandes de rôle (administrateurs) |
| `IsPhoneVerified` | Téléphone vérifié (code `phone_not_verified`) |
| `IsOwnerOrAdmin` | Permission objet : propriétaire (`obj.user`, ou `view.owner_field`) ou administrateur |
| Raccourcis | `IsProfessional`, `IsVerificationAgent`, `IsModerator` |

Exemple pour les phases suivantes :

```python
class PortfolioItemViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsProfessional, IsOwnerOrAdmin]

    def get_queryset(self):
        # Les objets d'autrui n'existent pas pour l'utilisateur : 404, pas 403.
        return PortfolioItem.objects.filter(profile__user=self.request.user)
```

Règles transverses :
- un objet d'un autre utilisateur renvoie **404** (pas de fuite d'existence) ;
- chaque refus 403 d'un utilisateur connecté est journalisé (`ACCESS_DENIED`, avec chemin et méthode) via le signal `apps.core.signals.access_denied`.

## 5. Endpoints

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/auth/roles/` | public | Rôles actifs et mode d'attribution |
| GET | `/auth/my-roles/` | connecté | Mes rôles actifs |
| POST | `/auth/my-roles/{code}/deactivate/` | connecté | Désactiver un de mes rôles en activation libre (sauf `CLIENT`) |
| GET | `/auth/role-requests/` | connecté | Mes demandes ; `?scope=all` (administrateurs) ; `?status=PENDING` |
| POST | `/auth/role-requests/` | connecté, 20/jour/IP | `{ "role": "RECRUITER", "reason": "…" }` |
| GET | `/auth/role-requests/{id}/` | demandeur ou administrateur (sinon 404) | Détail |
| POST | `/auth/role-requests/{id}/approve/` | `CanManageRoleRequests` | `{ "review_note": "…" }` facultatif |
| POST | `/auth/role-requests/{id}/reject/` | `CanManageRoleRequests` | `{ "review_note": "…" }` **obligatoire** |
| GET | `/auth/users/{user_id}/roles/` | `IsPlatformAdmin` | Rôles actifs d'un utilisateur |
| POST | `/auth/users/{user_id}/roles/` | `IsPlatformAdmin` (`ADMIN` : super-utilisateur) | `{ "role": "MODERATOR", "note": "…" }` |
| DELETE | `/auth/users/{user_id}/roles/{code}/` | `IsPlatformAdmin` | Retrait (un administrateur ne peut pas retirer son propre rôle `ADMIN`) |

Codes d'erreur : `role_not_requestable` (403), `role_already_active` (409), `role_request_pending` (409), `role_request_already_reviewed` (409), `role_not_deactivatable` (403), `phone_not_verified` (403).

## 6. Amorçage du premier administrateur

Aucun compte administrateur n'est créé automatiquement.

```powershell
# 1. Créer un super-utilisateur (mot de passe choisi de manière interactive)
docker compose exec backend python manage.py createsuperuser
# 2. (facultatif) lui donner aussi le rôle métier ADMIN
docker compose exec backend python manage.py assign_role +228XXXXXXXX ADMIN
```

Un super-utilisateur est administrateur de la plateforme même sans le rôle `ADMIN`. `is_staff` donne seulement accès à l'administration technique Django (`/admin/`) ; il n'accorde aucun rôle métier.

Commandes :

```powershell
docker compose exec backend python manage.py seed_roles          # recrée les rôles manquants (idempotent)
docker compose exec backend python manage.py seed_roles --sync   # resynchronise libellés et modes d'attribution
docker compose exec backend python manage.py assign_role +228XXXXXXXX MODERATOR
docker compose exec backend python manage.py assign_role +228XXXXXXXX MODERATOR --revoke
```

## 7. Interface

| Écran | Rôle requis (ergonomie) | Contenu |
|---|---|---|
| `/mon-espace` | connecté | Bienvenue, informations, statut du téléphone, sélecteur d'espace actif par rôle (préférence d'affichage locale), activation de rôles, suivi des demandes |
| `/mon-espace/administration/demandes-de-role` | `is_platform_admin` | Demandes en attente, approbation, refus motivé |

Les tableaux de bord métier de chaque espace (professionnel, formateur, recruteur…) seront construits dans les phases suivantes ; l'écran l'indique explicitement plutôt que d'afficher des outils fictifs.

## 8. Administration Django

Les rôles des utilisateurs, demandes, codes de vérification et journal de sécurité y sont en **lecture seule** : toute attribution passe par l'API ou la commande `assign_role` afin d'être contrôlée et journalisée. Les libellés, l'ordre et l'activation des rôles y sont modifiables ; la création et la suppression de rôles y sont désactivées (codes stables).
