# Stockage des médias et documents

> Phase 3 — `backend/apps/core/files.py`, réglages `STORAGES` et `MEDIA_LIMITS` (`config/settings/base.py`).

## 1. Deux stockages séparés

| Stockage | Emplacement (dev) | Contenu | Accès |
|---|---|---|---|
| `default` (public) | `backend/media/` → `/media/…` | Photos de profil et de couverture, logos, médias de portfolio | URL directe (servie par Django en développement uniquement ; Nginx ou S3 en production) |
| `private` | `backend/private_media/` | Justificatifs des qualifications | **Aucune URL.** Téléchargement via `GET /api/v1/profiles/qualifications/{id}/document/` après contrôle (titulaire ou administrateur), en pièce jointe, `Cache-Control: private, no-store`, chaque consultation par un administrateur journalisée |

Le stockage privé est **hors** de `MEDIA_ROOT` : il n'est jamais exposé par la route `/media/` (testé). Les deux dossiers sont exclus de Git et de l'image Docker.

## 2. Contrôles à chaque téléversement

1. **Extension** dans la liste autorisée (image : jpg, jpeg, png, webp ; vidéo : mp4 ; justificatif : pdf, jpg, jpeg, png).
2. **Taille** maximale (8 Mo image, 50 Mo vidéo, 10 Mo document par défaut) ; fichier vide refusé.
3. **Type réel** lu dans les premiers octets (signature JPEG, PNG, WebP, `ftyp` MP4, `%PDF`) et comparé à l'extension : un script renommé `photo.jpg` est refusé. Le `Content-Type` envoyé par le navigateur est ignoré.
4. **Images** : vérification de structure, décodage complet (limite anti-« bombe » de 40 mégapixels), application de l'orientation, copie des seuls pixels dans une image neuve (**suppression de toutes les métadonnées, dont la position GPS**), redimensionnement 1 600 px, réencodage **WebP** (qualité 80) et miniature 480 px. Un fichier piégé ne survit pas au réencodage.
5. **Nom de fichier aléatoire** (UUID) : le nom d'origine n'est jamais utilisé comme chemin (il est conservé à part, tronqué, pour l'affichage).
6. Permissions des fichiers sans exécution (`0644`) ; limitation de débit des téléversements (120/h/IP).
7. Les anciens fichiers sont supprimés lors d'un remplacement ou d'une suppression.

Côté navigateur, les photos sont **allégées avant l'envoi** (canvas, 1 600 px, JPEG 0,82) pour limiter les données mobiles ; le serveur refait toujours tous les contrôles.

## 3. Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `MEDIA_ROOT`, `PRIVATE_MEDIA_ROOT` | `backend/media`, `backend/private_media` | Emplacements |
| `MAX_IMAGE_UPLOAD_MB`, `MAX_VIDEO_UPLOAD_MB`, `MAX_DOCUMENT_UPLOAD_MB` | 8, 50, 10 | Tailles maximales |
| `IMAGE_MAX_DIMENSION`, `IMAGE_THUMBNAIL_DIMENSION` | 1600, 480 | Redimensionnement |
| `PORTFOLIO_VIDEO_ENABLED` | True | Autoriser les vidéos |
| `PORTFOLIO_MAX_ITEMS`, `PORTFOLIO_MAX_MEDIA_PER_ITEM` | 50, 10 | Limites |
| `THROTTLE_UPLOAD_RATE` | 120/hour | Téléversements par IP |

## 4. Types MIME

Les images Docker minimales ne connaissent pas toujours `.webp` : les médias étaient servis en `application/octet-stream`, ce qui, avec l'en-tête `nosniff`, peut empêcher leur affichage. Les types `image/webp` et `video/mp4` sont enregistrés au démarrage (`CoreConfig.ready`) ; vérifié : `Content-Type: image/webp`.

## 5. Production (préparé, non activé)

- Les fichiers passent par l'API de stockage de Django (`STORAGES`) : basculer vers un stockage compatible S3 consiste à ajouter `django-storages` + `boto3` et à changer `STORAGES` (bucket public pour `default`, bucket **privé** + URL présignées pour `private`), sans modifier le code métier.
- **Non fait en phase 3** : aucun fournisseur S3 n'est configuré ni testé ; ce n'est donc pas présenté comme fonctionnel. En attendant, les fichiers sont sur le disque du serveur (volume à sauvegarder).
- En production, `/media/` doit être servi par Nginx avec `X-Content-Type-Options: nosniff` et sans exécution de scripts ; `private_media` ne doit **jamais** être servi par Nginx.

## 6. Limites connues

- Traitement des images **synchrone** (quelques centaines de ms par photo) : Celery n'est pas encore en place.
- Pas d'antivirus (ClamAV) ; le réencodage neutralise les images, mais les PDF et MP4 sont stockés tels quels.
- Vidéos non transcodées et durée non contrôlée (pas de ffmpeg).
- Supprimer un compte depuis l'administration supprime les données en base mais **laisse les fichiers** sur le disque : une commande de nettoyage des fichiers orphelins est à prévoir.
