"""
Service des médias PUBLICS en développement, avec prise en charge des requêtes « Range ».

Les navigateurs (surtout Safari sur iPhone) exigent les requêtes partielles pour lire une vidéo et s'y déplacer ;
`django.views.static.serve` ne les gère pas. En production, Nginx ou le stockage objet s'en chargent.
"""

import mimetypes
import re

from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404, HttpResponse
from django.utils._os import safe_join
from django.views.decorators.http import require_GET

CHUNK = 1024 * 1024
RANGE = re.compile(r"bytes=(\d*)-(\d*)$")


@require_GET
def serve_media(request, path: str, document_root=None):
    try:
        full_path = safe_join(document_root, path)
    except (ValueError, SuspiciousFileOperation) as exc:
        raise Http404 from exc
    try:
        handle = open(full_path, "rb")  # noqa: SIM115 : fermé par FileResponse
    except (FileNotFoundError, IsADirectoryError, PermissionError) as exc:
        raise Http404 from exc
    handle.seek(0, 2)
    size = handle.tell()
    content_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"

    match = RANGE.match(request.headers.get("Range", "").strip())
    if not match or not (match.group(1) or match.group(2)):
        handle.seek(0)
        response = FileResponse(handle, content_type=content_type)
        response["Content-Length"] = str(size)
        response["Accept-Ranges"] = "bytes"
        return response

    start_text, end_text = match.groups()
    if start_text == "":  # « les N derniers octets »
        start, end = max(size - int(end_text), 0), size - 1
    else:
        start, end = int(start_text), int(end_text) if end_text else size - 1
    end = min(end, size - 1)
    if start >= size or start > end:
        handle.close()
        response = HttpResponse(status=416)
        response["Content-Range"] = f"bytes */{size}"
        return response

    handle.seek(start)
    length = end - start + 1
    data = handle.read(length)
    handle.close()
    response = HttpResponse(data, status=206, content_type=content_type)
    response["Content-Length"] = str(length)
    response["Content-Range"] = f"bytes {start}-{end}/{size}"
    response["Accept-Ranges"] = "bytes"
    return response
