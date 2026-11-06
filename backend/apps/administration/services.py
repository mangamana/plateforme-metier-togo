"""Enregistrement des actions sensibles dans le journal d'audit."""

from .models import AuditLog


def record(action: str, *, target, actor=None, **details) -> AuditLog:
    """
    Inscrit une action sensible. L'adresse IP (détail `ip`) n'est conservée que si `AUDIT_STORE_IP` est activé : une
    donnée personnelle ne se collecte que lorsqu'elle est justifiée.
    """
    from django.conf import settings

    ip = details.pop("ip", None)
    return AuditLog.objects.create(
        ip_address=ip if settings.AUDIT_STORE_IP else None,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_type=target._meta.label,
        target_id=str(target.pk),
        target_label=str(target)[:255],
        details=details,
    )
