# Phase 10 — Le fil de réalisations (accueil façon TikTok)

L'accueil de l'application n'est plus une page de menus : c'est un **fil de réalisations**. Les artisans publient des
photos et de courtes vidéos de leur travail, les clients font défiler et réagissent. Les anciennes grandes cases
(artisan, travail, formation, logement…) sont toujours là, sous **Services**.

## 1. Ce que voit et fait chaque personne

| Qui | Ce qu'elle peut faire |
| --- | --- |
| Visiteur (non connecté) | Faire défiler le fil, filtrer par métier, ouvrir le profil d'un artisan, partager un lien |
| Membre connecté | J'aime, garder pour plus tard, **écrire à l'artisan** à propos d'une réalisation, signaler |
| Artisan (rôle Professionnel, profil publié) | Publier (photos ou vidéo), voir et supprimer ses publications |
| Administration | Masquer / rétablir une publication (motif obligatoire, journal d'audit), traiter les signalements |

Navigation mobile : **Accueil · Services · Publier · Messages · Mon espace**.

## 2. Publier

- Une publication = du texte (3 à 2 000 caractères) + **une vidéo MP4 de 60 secondes au plus** *ou* **1 à 6 photos**
  (pas les deux). Lieu facultatif.
- Les photos sont nettoyées (métadonnées et position GPS retirées), redimensionnées et converties en WebP, comme partout.
- Les vidéos : signature du fichier vérifiée, **durée lue dans l'en-tête MP4** (refus au-delà de 60 s ou si illisible),
  taille maximale 50 Mo (`MAX_VIDEO_UPLOAD_MB`). Le serveur ne ré-encode pas les vidéos.
- Création en une seule requête ; si un fichier est refusé, **rien n'est conservé**.
- Conditions : rôle Professionnel et **profil publié**, sinon refus clair (`profile_not_published`).
- Limite : 30 publications par jour (`THROTTLE_POST_CREATE_RATE`), 50 réalisations par profil.
- Une publication est une **réalisation du portfolio** : elle apparaît aussi sur le profil public de l'artisan.

## 3. Règles de visibilité

Une publication est dans le fil si : publique, non masquée par la modération, profil publié et compte actif, avec au
moins un média. Sinon elle est introuvable (404) pour tous sauf son auteur (« Mes publications » indique l'état :
visible, privée ou masquée). Le fil ne montre **jamais** de téléphone ni d'adresse : seulement le nom, le métier, la
région et la photo de l'artisan.

## 4. Interface

- Plein écran vertical avec accrochage : une réalisation par écran ; la vidéo démarre seule (sans son) quand elle est
  à l'écran et s'arrête sinon ; seules la réalisation courante et ses voisines chargent leurs médias.
- Gros boutons **avec leur nom écrit dessous** : J'aime, Garder, Écrire, Partager, Plus (signaler / supprimer).
- Touche ↑ ↓ et boutons suivant/précédent au clavier et sur ordinateur ; son activable ; texte réglable avec « Aa ».
- Fil vide : invitation à publier. Un visiteur qui appuie sur J'aime/Garder/Écrire est envoyé se connecter puis revient.
- Le lien partagé `/publications/:id` ouvre une seule réalisation en plein écran.
- En développement, les médias sont servis avec les requêtes « Range » (indispensables à la lecture vidéo sur iPhone) ;
  en production, Nginx ou le stockage objet s'en chargent.

## 5. Endpoints (préfixe `/api/v1/`)

| Chemin | Rôle |
| --- | --- |
| `GET feed/` (`category`, `region`, `author`, `q`, `sort=popular`) | Le fil, 10 par page, public |
| `POST feed/posts/` (multipart : `caption`, `files[]`, `location_text`) | Publier |
| `GET feed/posts/{id}/` · `POST feed/posts/{id}/delete/` n'existe pas : `DELETE feed/posts/{id}/delete/` | Voir / supprimer la mienne |
| `POST·DELETE feed/posts/{id}/like/` · `…/save/` | J'aime, garder (idempotents) |
| `POST feed/posts/{id}/contact/` | Ouvrir la conversation avec l'artisan (une par personne et par publication) |
| `GET feed/mine/` · `GET feed/saved/` | Mes publications · mes réalisations gardées |
| `GET admin/posts/`, `POST admin/posts/{id}/{suspend,restore}/` | Modération |
| `POST reports/` (`target_type: portfolio_item`) | Signalement |

Routes frontend : `/` (fil), `/services`, `/publier`, `/mes-publications`, `/enregistrees`, `/publications/:id`,
`/admin-dashboard/posts`.

## 6. Modèles et migrations

Nouveaux : `PostLike`, `PostSave` (`feed/0001`). Modifiés : `PortfolioItem.suspended_by_admin` et `status_note`
(`portfolios/0002`), `Conversation.post` avec contrainte « un seul contexte » généralisée (`messaging/0007`), type de
notification `FEED` (`notifications/0007`).

## 7. Tests

- Backend : 30 tests (`apps/feed/tests`) : visibilité, publication photo/vidéo, durée, rejet des fichiers piégés,
  annulation complète, j'aime idempotent, enregistrements, contact, modération, signalements, service Range.
- Frontend : 12 tests (`feed.test.tsx`) et mise à jour des tests d'accueil et de navigation.
- Vérifié en direct (API réelle, Edge à 390 px) : fil visiteur, J'aime, ouverture de la conversation, page « Publier »
  sans débordement horizontal ; données d'essai supprimées.

## 8. Limites assumées

- **Pas de transcodage vidéo** : le téléphone doit produire un MP4 lisible (H.264). Les iPhone en « Haute efficacité »
  (HEVC) peuvent donner une vidéo illisible ailleurs : réglage « Le plus compatible » à conseiller. Un ré-encodage
  (ffmpeg) et des miniatures de vidéo seront nécessaires avant l'ouverture au public.
- Le fil est trié du plus récent au plus ancien (ou du plus aimé) ; **pas d'algorithme de recommandation** ni de
  géolocalisation « près de moi ».
- Pas de commentaires publics (les échanges passent par la messagerie, plus sûre) ni d'abonnements aux artisans.
- Le volume vidéo coûte du stockage et des données mobiles : prévoir un stockage objet et un CDN en production.

## 9. Commandes PowerShell

```powershell
docker compose exec backend python manage.py migrate
docker compose exec backend python -m pytest apps/feed -q
cd frontend; npx tsc -b; npx oxlint src; npx vitest run
```

## 10. Évolution : présentation proche de TikTok et profil d'artisan

- **Fil plein écran noir**, sans en-tête : onglets « Abonnements » et « Pour toi », recherche (nom, métier, travail,
  catégorie), colonne de droite (photo de l'artisan avec « + » pour suivre, J'aime, commentaires, garder, écrire,
  partager, plus), double appui pour aimer, barre de progression des vidéos.
- **Commentaires** (500 caractères, connexion requise) : supprimables par leur auteur ou par l'artisan, signalables,
  masquables par la modération. Seuls le prénom et l'initiale sont affichés.
- **Abonnements** aux artisans, avec notification.
- **Profil d'artisan** (`/professionnels/:slug`) : compteurs, boutons Suivre et **WhatsApp** (ouvre la discussion),
  grille à trois colonnes (Tout, Vidéos, Photos), onglet « Infos et avis ». Une vignette ouvre le défilement des
  réalisations de cet artisan.
- Sur **son propre profil**, l'artisan voit « Modifier le profil », « Publier » et **« Postuler à un emploi »**.
- **Numéro WhatsApp** : champ facultatif et distinct du numéro de connexion ; s'il est rempli, il est **public**
  (l'écran de saisie le dit).
- Endpoints ajoutés : `feed/posts/{id}/comments/`, `feed/comments/{id}/`, `feed/artists/{slug}/`,
  `feed/artists/{slug}/follow/`, filtres `following=1` et `type=video|photo`.
- Migrations : `profiles/0004`, `feed/0002`.

Ne sont **pas** reproduits : algorithme de recommandation, sons et musiques, filtres et montage, caméra intégrée,
directs, duos, réponses aux commentaires.
