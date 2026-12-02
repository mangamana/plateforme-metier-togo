"""
Règles du portfolio : limites, téléversement sécurisé des médias, image principale, ordre.
"""

from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.administration.services import record
from apps.core import files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.profiles.completion import refresh_completion
from apps.services.exceptions import InvalidTransition

from .models import PortfolioItem, PortfolioMedia

MediaType = PortfolioMedia.MediaType
MAX_VIDEOS_PER_ITEM = 1


def check_item_limit(profile) -> None:
    if profile.portfolio_items.count() >= settings.PORTFOLIO_MAX_ITEMS:
        raise ValidationError(
            {"non_field_errors": [f"Nombre maximal de réalisations atteint ({settings.PORTFOLIO_MAX_ITEMS})."]}
        )


def add_media(item: PortfolioItem, upload, caption: str = "") -> PortfolioMedia:
    """Valide puis enregistre une image (traitée en WebP) ou une vidéo MP4 (si autorisée)."""
    if item.media.count() >= settings.PORTFOLIO_MAX_MEDIA_PER_ITEM:
        raise ValidationError(
            {"file": [f"Nombre maximal de médias par réalisation atteint ({settings.PORTFOLIO_MAX_MEDIA_PER_ITEM})."]}
        )
    extension = (upload.name or "").rsplit(".", 1)[-1].lower() if upload else ""
    is_video = extension == "mp4"
    position = item.media.count()

    if is_video:
        if not settings.PORTFOLIO_VIDEO_ENABLED:
            raise PermissionDenied("Le téléversement de vidéos est désactivé.", code="video_disabled")
        if item.media.filter(media_type=MediaType.VIDEO).count() >= MAX_VIDEOS_PER_ITEM:
            raise ValidationError({"file": ["Une seule vidéo par réalisation."]})
        checked = files.check_upload(upload, files.VIDEO)
        media = PortfolioMedia(
            item=item,
            media_type=MediaType.VIDEO,
            size_bytes=checked.size,
            original_name=checked.original_name,
            caption=caption,
            sort_order=position,
        )
        checked.file.seek(0)
        media.file.save(files.random_name("mp4"), checked.file, save=False)
        media.save()
    else:
        checked = files.check_upload(upload, files.IMAGE)
        processed = files.process_image(checked)
        media = PortfolioMedia(
            item=item,
            media_type=MediaType.IMAGE,
            width=processed.width,
            height=processed.height,
            size_bytes=processed.content.size,
            original_name=checked.original_name,
            caption=caption,
            sort_order=position,
        )
        media.file.save(files.random_name("webp"), processed.content, save=False)
        media.thumbnail.save(files.random_name("webp"), processed.thumbnail, save=False)
        media.save()
        # La première image devient l'image principale.
        if item.cover_id is None:
            item.cover = media
            item.save(update_fields=["cover", "updated_at"])
    return media


def delete_media(media: PortfolioMedia) -> None:
    item = media.item
    with transaction.atomic():
        was_cover = item.cover_id == media.pk
        files.delete_file(media.file)
        files.delete_file(media.thumbnail)
        media.delete()
        if was_cover:
            item.cover = item.media.filter(media_type=MediaType.IMAGE).first()
            item.save(update_fields=["cover", "updated_at"])


def set_cover(item: PortfolioItem, media: PortfolioMedia) -> None:
    if media.item_id != item.pk or media.media_type != MediaType.IMAGE:
        raise ValidationError({"media": ["Choisissez une image de cette réalisation."]})
    item.cover = media
    item.save(update_fields=["cover", "updated_at"])


def delete_item(item: PortfolioItem) -> None:
    profile = item.profile
    with transaction.atomic():
        for media in item.media.all():
            files.delete_file(media.file)
            files.delete_file(media.thumbnail)
        item.delete()
    refresh_completion(profile)


def reorder(profile, ordered_ids: list) -> None:
    items = {str(item.pk): item for item in profile.portfolio_items.all()}
    unknown = [str(i) for i in ordered_ids if str(i) not in items]
    if unknown:
        raise ValidationError({"ids": ["Réalisation inconnue dans la liste."]})
    with transaction.atomic():
        for position, item_id in enumerate(ordered_ids):
            PortfolioItem.objects.filter(pk=item_id, profile=profile).update(sort_order=position)


# --------------------------------------------------------------------------
# Modération (publications du fil)
# --------------------------------------------------------------------------
def admin_suspend(item: PortfolioItem, admin, note: str = "") -> PortfolioItem:
    item.suspended_by_admin = True
    item.status_note = (note or "Masquée par l'administration.")[:255]
    item.save(update_fields=["suspended_by_admin", "status_note", "updated_at"])
    record("portfolio_item.suspended_by_admin", target=item, actor=admin, note=note)
    notify(
        item.profile.user,
        NotificationType.FEED,
        "Publication masquée",
        item.status_note,
        "/espace-professionnel/portfolio",
    )
    return item


def admin_restore(item: PortfolioItem, admin) -> PortfolioItem:
    if not item.suspended_by_admin:
        raise InvalidTransition("Cette publication n'est pas masquée par la modération.")
    item.suspended_by_admin, item.status_note = False, ""
    item.save(update_fields=["suspended_by_admin", "status_note", "updated_at"])
    record("portfolio_item.restored_by_admin", target=item, actor=admin)
    return item
