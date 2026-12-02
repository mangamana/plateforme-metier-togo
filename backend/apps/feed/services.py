"""Règles du fil : visibilité, création d'une publication en une fois, « j'aime », enregistrements, filtres."""

from django.conf import settings
from django.db import IntegrityError
from django.db.models import Count, Exists, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.administration.services import record
from apps.core import files
from apps.messaging.services import is_blocked_between
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.portfolios import services as portfolio_services
from apps.portfolios.models import PortfolioItem, PortfolioMedia
from apps.profiles.models import ProfessionalProfile

from .models import Follow, PostComment, PostLike, PostSave

MAX_CAPTION = 2000


def visible_posts():
    """Publications visibles par tous : publiques, non masquées, d'un profil publié, avec au moins un média."""
    return PortfolioItem.objects.filter(
        visibility_status=PortfolioItem.Visibility.PUBLIC,
        suspended_by_admin=False,
        profile__visibility_status=ProfessionalProfile.Visibility.PUBLISHED,
        profile__user__is_active=True,
    ).filter(Exists(PortfolioMedia.objects.filter(item=OuterRef("pk"))))


def _count(related):
    """Compteur en sous-requête : plusieurs jointures se multiplieraient entre elles."""
    rows = related.filter(item=OuterRef("pk")).order_by().values("item").annotate(n=Count("pk")).values("n")
    return Coalesce(Subquery(rows, output_field=IntegerField()), 0)


def annotate(queryset, user):
    """Compteurs et état « j'aime / enregistré » de la personne connectée."""
    queryset = queryset.select_related("profile__user", "profile__region", "profession", "category", "location")
    queryset = queryset.prefetch_related("media").annotate(
        likes_count=_count(PostLike.objects.all()),
        saves_count=_count(PostSave.objects.all()),
        comments_count=_count(PostComment.objects.filter(is_hidden=False)),
    )
    if user is not None and user.is_authenticated:
        return queryset.annotate(
            liked_by_me=Exists(PostLike.objects.filter(item=OuterRef("pk"), user=user)),
            saved_by_me=Exists(PostSave.objects.filter(item=OuterRef("pk"), user=user)),
            followed_by_me=Exists(Follow.objects.filter(profile=OuterRef("profile_id"), follower=user)),
        )
    return queryset


def feed(user, params):
    """Le fil : du plus récent au plus ancien, ou du plus aimé ; filtres métier, catégorie, région, auteur, texte."""
    queryset = annotate(visible_posts(), user)
    if value := params.get("profession"):
        queryset = queryset.filter(Q(profession_id=value) | Q(profile__main_profession_id=value))
    if value := params.get("category"):
        queryset = queryset.filter(category_id=value)
    if value := params.get("region"):
        queryset = queryset.filter(profile__region_id=value)
    if value := params.get("author"):
        queryset = queryset.filter(profile__slug=value)
    if value := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(title__unaccent__icontains=value)
            | Q(description__unaccent__icontains=value)
            | Q(profile__user__first_name__unaccent__icontains=value)
            | Q(profile__user__last_name__unaccent__icontains=value)
            | Q(profile__user__display_name__unaccent__icontains=value)
            | Q(profession__name__unaccent__icontains=value)
        )
    if kind := {"video": "VIDEO", "photo": "IMAGE"}.get(params.get("type", "")):
        queryset = queryset.filter(Exists(PortfolioMedia.objects.filter(item=OuterRef("pk"), media_type=kind)))
    if params.get("following") == "1":
        if user is None or not user.is_authenticated:
            return queryset.none()
        queryset = queryset.filter(profile_id__in=Follow.objects.filter(follower=user).values("profile_id"))
    if params.get("sort") == "popular":
        return queryset.order_by("-likes_count", "-created_at", "-id")
    return queryset.order_by("-created_at", "-id")


def get_visible_post(pk, user) -> PortfolioItem:
    try:
        return annotate(visible_posts(), user).get(pk=pk)
    except (PortfolioItem.DoesNotExist, ValueError, TypeError) as exc:
        raise NotFound("Publication introuvable.") from exc


def _validate_uploads(uploads: list) -> None:
    if not uploads:
        raise ValidationError({"files": ["Ajoutez une vidéo ou au moins une photo."]})
    videos = [u for u in uploads if (u.name or "").lower().endswith(".mp4")]
    if videos and len(uploads) > 1:
        raise ValidationError({"files": ["Une publication contient soit une vidéo, soit des photos."]})
    if len(uploads) > settings.FEED_MAX_PHOTOS_PER_POST:
        raise ValidationError({"files": [f"Maximum {settings.FEED_MAX_PHOTOS_PER_POST} photos par publication."]})
    for video in videos:
        files.check_upload(video, files.VIDEO)
        duration = files.mp4_duration_seconds(video)
        if duration is None:
            raise ValidationError({"files": ["Vidéo illisible. Enregistrez-la à nouveau au format MP4 (H.264)."]})
        if duration > settings.FEED_MAX_VIDEO_SECONDS:
            raise ValidationError(
                {"files": [f"Vidéo trop longue (maximum {settings.FEED_MAX_VIDEO_SECONDS} secondes)."]}
            )


def create_post(
    profile: ProfessionalProfile, caption: str, uploads: list, profession=None, location_text=""
) -> PortfolioItem:
    """Crée une publication complète (texte + médias) ; si un média est refusé, rien n'est conservé."""
    if profile.visibility_status != ProfessionalProfile.Visibility.PUBLISHED:
        raise PermissionDenied(
            "Publiez d'abord votre profil pour apparaître dans le fil.", code="profile_not_published"
        )
    caption = (caption or "").strip()
    if len(caption) < 3:
        raise ValidationError({"caption": ["Décrivez votre réalisation en quelques mots."]})
    if len(caption) > MAX_CAPTION:
        raise ValidationError({"caption": [f"Texte trop long ({MAX_CAPTION} caractères maximum)."]})
    _validate_uploads(uploads)
    portfolio_services.check_item_limit(profile)

    profession = profession or profile.main_profession
    first_line = caption.splitlines()[0]
    item = PortfolioItem.objects.create(
        profile=profile,
        title=first_line[:120] if len(first_line) >= 3 else caption[:120],
        description=caption,
        profession=profession,
        category=profession.category if profession else None,
        location_text=(location_text or "")[:120],
        location=profile.commune or profile.prefecture or profile.region,
        sort_order=profile.portfolio_items.count(),
    )
    try:
        for upload in uploads:
            portfolio_services.add_media(item, upload)
    except Exception:
        portfolio_services.delete_item(item)
        raise
    return item


def set_like(user, item: PortfolioItem, liked: bool) -> None:
    if liked:
        try:
            PostLike.objects.get_or_create(user=user, item=item)
        except IntegrityError:  # deux appuis simultanés : l'état voulu est déjà atteint
            pass
    else:
        PostLike.objects.filter(user=user, item=item).delete()


def set_save(user, item: PortfolioItem, saved: bool) -> None:
    if saved:
        try:
            PostSave.objects.get_or_create(user=user, item=item)
        except IntegrityError:
            pass
    else:
        PostSave.objects.filter(user=user, item=item).delete()


def saved_posts(user):
    mine = PostSave.objects.filter(user=user, item=OuterRef("pk"))
    return (
        annotate(visible_posts().filter(Exists(mine)), user)
        .annotate(saved_at=Subquery(mine.values("created_at")[:1]))
        .order_by("-saved_at", "-id")
    )


# --------------------------------------------------------------------------
# Commentaires
# --------------------------------------------------------------------------
def comments_of(item: PortfolioItem):
    return item.comments.filter(is_hidden=False, author__is_active=True).select_related("author", "item__profile")


def add_comment(user, item: PortfolioItem, body: str) -> PostComment:
    body = (body or "").strip()
    if not body:
        raise ValidationError({"body": ["Écrivez votre commentaire."]})
    if len(body) > 500:
        raise ValidationError({"body": ["Commentaire trop long (500 caractères maximum)."]})
    owner = item.profile.user
    if owner.pk != user.pk and is_blocked_between(user, owner):
        raise PermissionDenied("Vous ne pouvez pas commenter cette publication.", code="user_blocked")
    comment = PostComment.objects.create(item=item, author=user, body=body)
    if owner.pk != user.pk:
        notify(
            owner,
            NotificationType.FEED,
            "Nouveau commentaire",
            body[:120],
            f"/publications/{item.pk}",
            collapse_key=f"comments:{item.pk}",
        )
    return comment


def delete_comment(user, comment: PostComment) -> None:
    """L'auteur du commentaire ou l'artisan propriétaire de la publication peut le supprimer."""
    if user.pk not in (comment.author_id, comment.item.profile.user_id):
        raise NotFound("Commentaire introuvable.")
    comment.delete()


def admin_hide_comment(comment: PostComment, admin, note: str = "") -> PostComment:
    comment.is_hidden = True
    comment.save(update_fields=["is_hidden", "updated_at"])
    record("post_comment.hidden_by_admin", target=comment, actor=admin, note=note)
    return comment


def admin_restore_comment(comment: PostComment, admin) -> PostComment:
    comment.is_hidden = False
    comment.save(update_fields=["is_hidden", "updated_at"])
    record("post_comment.restored_by_admin", target=comment, actor=admin)
    return comment


# --------------------------------------------------------------------------
# Artisans : abonnements et en-tête de profil
# --------------------------------------------------------------------------
def public_artist(slug: str) -> ProfessionalProfile:
    profile = (
        ProfessionalProfile.objects.select_related("user", "region")
        .filter(slug=slug, visibility_status=ProfessionalProfile.Visibility.PUBLISHED, user__is_active=True)
        .first()
    )
    if profile is None:
        raise NotFound("Profil introuvable.")
    return profile


def set_follow(user, profile: ProfessionalProfile, followed: bool) -> None:
    if profile.user_id == user.pk:
        raise ValidationError({"non_field_errors": ["Vous ne pouvez pas vous suivre vous-même."]})
    if not followed:
        Follow.objects.filter(follower=user, profile=profile).delete()
        return
    try:
        _, created = Follow.objects.get_or_create(follower=user, profile=profile)
    except IntegrityError:
        return
    if created:
        notify(
            profile.user,
            NotificationType.FEED,
            "Nouvel abonné",
            "Une personne suit maintenant vos réalisations.",
            f"/professionnels/{profile.slug}",
            collapse_key="followers",
        )


def artist_stats(profile: ProfessionalProfile, viewer) -> dict:
    posts = visible_posts().filter(profile=profile)
    connected = viewer is not None and viewer.is_authenticated
    return {
        "followers": profile.followers.filter(follower__is_active=True).count(),
        "following": Follow.objects.filter(follower_id=profile.user_id).count(),
        "likes": PostLike.objects.filter(item__in=posts).count(),
        "posts_count": posts.count(),
        "is_followed": connected and Follow.objects.filter(follower=viewer, profile=profile).exists(),
        "is_me": connected and profile.user_id == viewer.pk,
    }
