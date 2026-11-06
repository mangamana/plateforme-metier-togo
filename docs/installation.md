# Guide d'installation

Guide pas à pas pour installer l'environnement de développement sur un poste **Windows** (PowerShell).
Les équivalents Linux/macOS sont indiqués lorsque les commandes diffèrent. Le résumé des commandes est dans le
[README](../README.md).

## 1. Installer les outils

1. **Docker Desktop** : https://www.docker.com/products/docker-desktop/ — activer le moteur WSL 2 si demandé.
   Vérifier :
   ```powershell
   docker --version          # Docker version 29.x
   docker compose version    # Docker Compose version v2+ / v5
   ```
2. **Git** : https://git-scm.com/
3. *(Optionnel, hors Docker)* **Python 3.12** et **Node.js 24**.

## 2. Récupérer le projet et créer `.env`

```powershell
cd $HOME\Desktop
git clone <url-du-depot> PLATEFORME-METIERS-TOGO
cd PLATEFORME-METIERS-TOGO
Copy-Item .env.example .env
```

Générer une clé secrète et un mot de passe de base, puis les coller dans `.env` :

```powershell
python -c "import secrets; print('DJANGO_SECRET_KEY=' + secrets.token_urlsafe(64)); print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(24))"
```

> Le mot de passe PostgreSQL est fixé **à la création du volume**. Le modifier ensuite dans `.env` ne change pas
> le mot de passe de la base existante.

## 3. Vérifier que les ports sont libres

Par défaut : `5440` (PostgreSQL), `8010` (API), `5173` (frontend).

```powershell
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 5440,8010,5173
```

Aucune ligne = ports libres. Sinon, modifier `POSTGRES_HOST_PORT`, `BACKEND_HOST_PORT` ou `FRONTEND_HOST_PORT`
dans `.env` (et `VITE_API_BASE_URL` / `CORS_ALLOWED_ORIGINS` en conséquence).

## 4. Démarrer

```powershell
docker compose up -d --build
docker compose ps
```

Résultat attendu (après 30 à 60 secondes) :

```
SERVICE    STATUS
backend    Up ... (healthy)
db         Up ... (healthy)
frontend   Up ... (healthy)
```

Ordre de démarrage garanti par les healthchecks : `db` prête → `backend` (migrations puis serveur) → `frontend`.

## 5. Vérifier l'installation

| Vérification | Commande ou adresse | Résultat attendu |
|---|---|---|
| API | `curl.exe http://localhost:8010/api/v1/health/` | `{"status":"ok",...}` |
| Base de données | `curl.exe http://localhost:8010/api/v1/health/db/` | `"database":"reachable"` et `"postgis":true` |
| Documentation | http://localhost:8010/api/v1/docs/ | Interface Swagger |
| Application | http://localhost:5173 | Page d'accueil |
| Liaison frontend ↔ backend | http://localhost:5173/statut | Trois cartes « Opérationnel » |
| Tests backend | `docker compose exec backend pytest` | Tous les tests passent |

## 5 bis. Phase 4 — migrations et tâches planifiées

Les migrations s'appliquent au démarrage du conteneur `backend`. Pour les lancer à la main puis exécuter les tâches périodiques (expiration, rappels) :

```powershell
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py run_scheduled_tasks
```

Les nouvelles variables (durées, limites, débits) figurent dans `.env.example` ; les valeurs par défaut conviennent au développement. Les SMS réels restent désactivés (`NOTIFICATION_SMS_ENABLED=false`).

## 5 ter. Phase 5 — formations

La phase 5 ajoute la dépendance `reportlab` (PDF des attestations) : reconstruire l'image du backend puis appliquer les migrations.

```powershell
docker compose up -d --build
docker compose exec backend python manage.py migrate
```

Variables ajoutées (voir `.env.example`) : `TRAINING_REQUIRE_APPROVAL`, `TRAINING_REMINDER_DAYS`, `PUBLIC_APP_URL`
(adresse imprimée sur les attestations), `THROTTLE_TRAINING_CREATE_RATE`, `THROTTLE_TRAINING_APPLY_RATE`,
`THROTTLE_CERTIFICATE_VERIFY_RATE`. Le rappel « la formation commence bientôt » est envoyé par
`docker compose exec backend python manage.py run_scheduled_tasks`.

## 5 quater. Phase 6 — emploi et missions

Aucune nouvelle dépendance. Appliquer les migrations (`jobs`, `messaging`, `notifications`, `profiles`) :

```powershell
docker compose exec backend python manage.py migrate
```

Variables ajoutées (voir `.env.example`) : `JOBS_REQUIRE_APPROVAL`, `THROTTLE_JOB_CREATE_RATE`, `THROTTLE_JOB_APPLY_RATE`.
`run_scheduled_tasks` expire désormais aussi les offres dont la date limite est passée.

## 6. Créer un administrateur

```powershell
docker compose exec backend python manage.py createsuperuser
```

Puis se connecter sur http://localhost:8010/admin/ avec le numéro au format `+228XXXXXXXX`.

## 7. Travailler hors Docker (optionnel)

La base reste dans Docker. Voir les sections 6 et 7 du [README](../README.md).
Le backend lit `POSTGRES_HOST=localhost` et `POSTGRES_PORT=5440` du `.env` ; dans Docker, ces valeurs sont
remplacées par `db` et `5432` (voir `docker-compose.yml`).

## 8. Sauvegarder et restaurer la base (développement)

Le fichier est produit dans le conteneur puis copié : une redirection `>` de PowerShell 5.1 corromprait
ce fichier binaire.

```powershell
# Sauvegarde
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/sauvegarde.dump'
docker compose cp db:/tmp/sauvegarde.dump .\sauvegarde.dump

# Restauration (remplace les données de la base par celles de la sauvegarde)
docker compose cp .\sauvegarde.dump db:/tmp/sauvegarde.dump
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists /tmp/sauvegarde.dump'
```

La procédure de sauvegarde de production (automatisée, chiffrée, testée) sera mise en place en phase 7/9.

## 9. Réinitialiser complètement l'environnement

> ⚠️ Supprime **toutes les données** de la base locale.

```powershell
docker compose down -v
docker compose up -d --build
```
