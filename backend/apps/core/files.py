"""
Validation et traitement sécurisés des fichiers téléversés (docs/media-storage.md).

- Le type réel est déterminé par la SIGNATURE binaire du fichier (jamais par l'extension
  ni par le Content-Type envoyé par le navigateur, qui peuvent être falsifiés) ; l'extension
  doit en plus correspondre au type détecté.
- Les tailles sont limitées (settings.MEDIA_LIMITS).
- Les images sont décodées par Pillow, débarrassées de leurs métadonnées (EXIF, dont la
  position GPS), redimensionnées puis réencodées en WebP : un fichier piégé ne survit pas
  au réencodage.
- Les noms de fichiers sont aléatoires (UUID) : le nom d'origine n'est jamais utilisé
  comme chemin.
"""

import io
import uuid
from dataclasses import dataclass
from pathlib import PurePath

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

# Protection contre les « bombes de décompression ».
Image.MAX_IMAGE_PIXELS = 40_000_000

IMAGE = "image"
VIDEO = "video"
DOCUMENT = "document"

ALLOWED_EXTENSIONS = {
    IMAGE: {"jpg", "jpeg", "png", "webp"},
    VIDEO: {"mp4"},
    DOCUMENT: {"pdf", "jpg", "jpeg", "png"},
}

EXTENSION_FAMILY = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "mp4": "mp4", "pdf": "pdf"}


def detect_format(head: bytes) -> str | None:
    """Format réel d'après les premiers octets du fichier."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp":
        return "mp4"
    if head.startswith(b"%PDF-"):
        return "pdf"
    return None


def mp4_duration_seconds(file) -> float | None:
    """
    Durée d'une vidéo MP4 lue dans son en-tête (boîte « mvhd » de « moov »), sans décoder la vidéo.
    Retourne None si l'en-tête est illisible ou indique une durée nulle (par exemple un MP4 fragmenté).
    """
    try:
        file.seek(0, 2)
        end = file.tell()
        position = 0
        while position + 8 <= end:
            file.seek(position)
            header = file.read(8)
            size, box = int.from_bytes(header[:4], "big"), header[4:8]
            header_size = 8
            if size == 1:
                size, header_size = int.from_bytes(file.read(8), "big"), 16
            elif size == 0:
                size = end - position
            if size < header_size:
                return None
            if box == b"moov":
                return _duration_from_moov(file, position + header_size, position + size)
            position += size
    except (OSError, ValueError):
        return None
    finally:
        file.seek(0)
    return None


def _duration_from_moov(file, start: int, stop: int) -> float | None:
    position = start
    while position + 8 <= stop:
        file.seek(position)
        header = file.read(8)
        size, box = int.from_bytes(header[:4], "big"), header[4:8]
        if size < 8:
            return None
        if box == b"mvhd":
            body = file.read(32)
            version = body[0]
            if version == 1:
                timescale = int.from_bytes(body[20:24], "big")
                duration = int.from_bytes(body[24:32], "big")
            else:
                timescale = int.from_bytes(body[12:16], "big")
                duration = int.from_bytes(body[16:20], "big")
            return duration / timescale if timescale and duration else None
        position += size
    return None


@dataclass(frozen=True)
class CheckedUpload:
    file: object
    kind: str
    real_format: str
    size: int
    original_name: str


def _extension(name: str) -> str:
    return PurePath(name or "").suffix.lower().lstrip(".")


def safe_original_name(name: str) -> str:
    """Nom d'origine conservé uniquement pour l'affichage (sans chemin, longueur limitée)."""
    return PurePath(name or "fichier").name[:120]


def check_upload(uploaded, kind: str) -> CheckedUpload:
    """Vérifie extension, signature et taille. Lève ValidationError avec un message clair."""
    if uploaded is None:
        raise ValidationError({"file": ["Aucun fichier reçu."]})
    limits = settings.MEDIA_LIMITS
    max_mb = {IMAGE: limits["image_max_mb"], VIDEO: limits["video_max_mb"], DOCUMENT: limits["document_max_mb"]}[kind]
    allowed = ALLOWED_EXTENSIONS[kind]

    extension = _extension(uploaded.name)
    if extension not in allowed:
        formats = ", ".join(sorted(e.upper() for e in allowed))
        raise ValidationError({"file": [f"Format non autorisé. Formats acceptés : {formats}."]})
    if uploaded.size > max_mb * 1024 * 1024:
        raise ValidationError({"file": [f"Fichier trop volumineux (maximum {max_mb} Mo)."]})
    if uploaded.size == 0:
        raise ValidationError({"file": ["Le fichier est vide."]})

    uploaded.seek(0)
    head = uploaded.read(32)
    uploaded.seek(0)
    real_format = detect_format(head)
    if real_format is None or real_format != EXTENSION_FAMILY[extension]:
        raise ValidationError({"file": ["Le contenu du fichier ne correspond pas à son format déclaré."]})

    return CheckedUpload(uploaded, kind, real_format, uploaded.size, safe_original_name(uploaded.name))


@dataclass(frozen=True)
class ProcessedImage:
    content: ContentFile
    thumbnail: ContentFile
    width: int
    height: int


def _encode_webp(image: Image.Image, max_side: int) -> tuple[ContentFile, int, int]:
    copy = image.copy()
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    copy.save(buffer, format="WEBP", quality=80, method=4)
    return ContentFile(buffer.getvalue()), copy.width, copy.height


def process_image(checked: CheckedUpload) -> ProcessedImage:
    """Décode, corrige l'orientation, supprime les métadonnées, redimensionne et réencode en WebP."""
    try:
        checked.file.seek(0)
        with Image.open(checked.file) as probe:
            probe.verify()  # structure du fichier
        checked.file.seek(0)
        image = Image.open(checked.file)
        image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValidationError({"file": ["Image illisible ou corrompue."]}) from exc

    image = ImageOps.exif_transpose(image)  # applique la rotation puis on repart sans EXIF
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    # Nouvelle image vierge : seuls les pixels sont copiés, aucune métadonnée (EXIF, XMP, ICC…).
    clean = Image.new(image.mode, image.size)
    clean.paste(image)

    limits = settings.MEDIA_LIMITS
    content, width, height = _encode_webp(clean, limits["image_max_dimension"])
    thumbnail, _, _ = _encode_webp(clean, limits["thumbnail_dimension"])
    return ProcessedImage(content=content, thumbnail=thumbnail, width=width, height=height)


def random_name(extension: str) -> str:
    return f"{uuid.uuid4().hex}.{extension}"


def delete_file(field_file) -> None:
    """Supprime le fichier physique d'un champ (sans erreur s'il n'existe plus)."""
    if field_file:
        field_file.storage.delete(field_file.name)


def replace_image(instance, field_name: str, upload, thumbnail_field: str | None = None) -> ProcessedImage:
    """
    Valide, traite et enregistre une image sur `instance.field_name` (et sa miniature),
    puis supprime les anciens fichiers. Retourne l'image traitée.
    """
    processed = process_image(check_upload(upload, IMAGE))
    old_files = [getattr(instance, field_name)]
    if thumbnail_field:
        old_files.append(getattr(instance, thumbnail_field))
    old_names = [f.name for f in old_files if f]

    getattr(instance, field_name).save(random_name("webp"), processed.content, save=False)
    if thumbnail_field:
        getattr(instance, thumbnail_field).save(random_name("webp"), processed.thumbnail, save=False)
    update_fields = [field_name] + ([thumbnail_field] if thumbnail_field else [])
    if hasattr(instance, "updated_at"):
        update_fields.append("updated_at")
    instance.save(update_fields=update_fields)

    storage = getattr(instance, field_name).storage
    for name in old_names:
        storage.delete(name)
    return processed


def clear_image(instance, field_name: str, thumbnail_field: str | None = None) -> None:
    fields = [field_name] + ([thumbnail_field] if thumbnail_field else [])
    for name in fields:
        delete_file(getattr(instance, name))
        setattr(instance, name, "")
    if hasattr(instance, "updated_at"):
        fields.append("updated_at")
    instance.save(update_fields=fields)


@dataclass(frozen=True)
class StoredAttachment:
    """Fichier prêt à être enregistré dans le stockage privé."""

    content: ContentFile
    extension: str
    content_type: str
    size: int
    original_name: str
    kind: str  # "image" ou "document"


CONTENT_TYPES = {"webp": "image/webp", "pdf": "application/pdf"}


def prepare_attachment(upload, max_mb: int | None = None) -> StoredAttachment:
    """
    Valide une pièce jointe (PDF, JPG, PNG, WebP) puis la prépare : les images sont
    nettoyées et réencodées en WebP, les PDF conservés tels quels (signature vérifiée).
    """
    if upload is None:
        raise ValidationError({"file": ["Aucun fichier reçu."]})
    extension = _extension(upload.name)
    allowed = ALLOWED_EXTENSIONS[DOCUMENT] | {"webp"}
    if extension not in allowed:
        formats = ", ".join(sorted(e.upper() for e in allowed))
        raise ValidationError({"file": [f"Format non autorisé. Formats acceptés : {formats}."]})
    limit = max_mb or settings.MEDIA_LIMITS["document_max_mb"]
    if upload.size > limit * 1024 * 1024:
        raise ValidationError({"file": [f"Fichier trop volumineux (maximum {limit} Mo)."]})
    if upload.size == 0:
        raise ValidationError({"file": ["Le fichier est vide."]})
    upload.seek(0)
    real_format = detect_format(upload.read(32))
    upload.seek(0)
    if real_format is None or real_format != EXTENSION_FAMILY[extension]:
        raise ValidationError({"file": ["Le contenu du fichier ne correspond pas à son format déclaré."]})
    checked = CheckedUpload(upload, DOCUMENT, real_format, upload.size, safe_original_name(upload.name))
    if real_format == "pdf":
        upload.seek(0)
        content = ContentFile(upload.read())
        return StoredAttachment(content, "pdf", CONTENT_TYPES["pdf"], upload.size, checked.original_name, "document")
    processed = process_image(checked)
    return StoredAttachment(
        processed.content, "webp", CONTENT_TYPES["webp"], processed.content.size, checked.original_name, "image"
    )
