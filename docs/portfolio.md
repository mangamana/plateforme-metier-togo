# Portfolio

> Phase 3 — `backend/apps/portfolios`, `frontend/src/modules/professional/pages/PortfolioPage.tsx`.

## 1. Modèles

| Modèle | Champs |
|---|---|
| `PortfolioItem` | profil, titre, description, métier, catégorie (déduite du métier si absente), date de réalisation, localité ou lieu libre, `is_featured`, `visibility_status` (`PUBLIC` / `PRIVATE`), ordre, image principale (`cover`) |
| `PortfolioMedia` | réalisation, type (`IMAGE` / `VIDEO`), fichier, miniature, largeur, hauteur, taille, nom d'origine (affichage seulement), légende, ordre |

## 2. Règles

- **Aucune photo obligatoire** : une réalisation peut n'avoir qu'un titre et une description.
- Limites (configurables) : 50 réalisations par profil, 10 médias par réalisation, **1 vidéo** par réalisation.
- La première image devient automatiquement l'image principale ; supprimer l'image principale fait passer la suivante en principale.
- Réalisation **privée** : visible uniquement par son titulaire, jamais dans le profil public ni l'aperçu.
- « Mise en avant » : affichée en premier. Ordre modifiable (`POST /profiles/me/portfolio/reorder/`).
- Supprimer une réalisation supprime aussi ses fichiers ; supprimer un média supprime ses fichiers.
- Seules les réalisations publiques comptent dans la complétion.

## 3. Formats

| Type | Formats acceptés | Taille max (défaut) | Traitement |
|---|---|---|---|
| Image | JPG, JPEG, PNG, WebP | 8 Mo | Vérification de la signature, décodage, suppression des métadonnées (dont GPS), redimensionnement 1 600 px, réencodage **WebP**, miniature 480 px |
| Vidéo | MP4 | 50 Mo | Vérification de la signature (`ftyp`), stockage tel quel (pas de transcodage, durée non contrôlée) |

Détail de la sécurité des fichiers : [`media-storage.md`](media-storage.md).

## 4. API (titulaire uniquement, rôle PROFESSIONAL)

| Méthode | Route |
|---|---|
| GET / POST | `/profiles/me/portfolio/` |
| GET / PATCH / DELETE | `/profiles/me/portfolio/{id}/` |
| POST | `/profiles/me/portfolio/{id}/media/` (multipart : `file`, `caption`) |
| DELETE | `/profiles/me/portfolio/{id}/media/{media_id}/` |
| POST | `/profiles/me/portfolio/{id}/media/{media_id}/set-cover/` |
| POST | `/profiles/me/portfolio/reorder/` (`{"ids": [...]}`) |

Une réalisation d'un autre professionnel renvoie 404 (testé sur lecture, modification, suppression et téléversement).

## 5. Interface

Liste des réalisations (miniature, badges publique/privée, nombre de médias), ajout et modification dans la page, téléversement de plusieurs photos à la fois (**allégées dans le navigateur** avant l'envoi), aperçu des miniatures, choix de l'image principale, monter/descendre, suppression avec confirmation explicite (« action définitive »).
