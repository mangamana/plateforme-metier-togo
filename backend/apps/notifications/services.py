"""
Création des notifications (appelée explicitement par les services métier, jamais par signal).

Toute notification respecte les préférences de l'utilisateur ; les messages répétitifs
d'une même conversation sont regroupés (collapse_key) pour ne pas inonder la liste.
"""

from collections.abc import Iterable

from django.utils import timezone

from . import channels
from .models import Notification, NotificationPreference, NotificationType

MAX_RECIPIENTS = 500


def notify(user, type_: str, title: str, body: str = "", target_url: str = "", data=None, collapse_key: str = ""):
    """Notifie un utilisateur selon ses préférences. Retourne la notification, ou None si désactivée."""
    pref = NotificationPreference.objects.filter(user=user, type=type_).first()
    in_app = pref.in_app if pref else True
    sent: list[str] = []
    notification = None

    if in_app:
        if collapse_key:
            notification = Notification.objects.filter(
                user=user, collapse_key=collapse_key, read_at__isnull=True
            ).first()
        if notification:
            notification.title, notification.body, notification.target_url = title[:160], body[:400], target_url
            notification.data = data or {}
            notification.updated_at = timezone.now()
            notification.save()
        else:
            notification = Notification.objects.create(
                user=user,
                type=type_,
                title=title[:160],
                body=body[:400],
                target_url=target_url,
                data=data or {},
                collapse_key=collapse_key,
            )
        sent.append("in_app")
    if pref and pref.sms and channels.deliver_sms(user, title, body):
        sent.append("sms")
    if notification and sent != notification.channels_sent:
        notification.channels_sent = sent
        notification.save(update_fields=["channels_sent"])
    return notification


def notify_many(users: Iterable, type_: str, title: str, body: str = "", target_url: str = "", data=None) -> int:
    """Notification groupée (ex. nouvelle demande) : une requête pour les préférences, un bulk_create."""
    users = list(users)[:MAX_RECIPIENTS]
    muted = set(
        NotificationPreference.objects.filter(user__in=users, type=type_, in_app=False).values_list(
            "user_id", flat=True
        )
    )
    rows = [
        Notification(
            user=user,
            type=type_,
            title=title[:160],
            body=body[:400],
            target_url=target_url,
            data=data or {},
            channels_sent=["in_app"],
        )
        for user in users
        if user.pk not in muted
    ]
    Notification.objects.bulk_create(rows)
    return len(rows)


def preferences_for(user) -> list[dict]:
    stored = {p.type: p for p in NotificationPreference.objects.filter(user=user)}
    return [
        {
            "type": value,
            "label": label,
            "in_app": stored[value].in_app if value in stored else True,
            "sms": stored[value].sms if value in stored else False,
            "email": stored[value].email if value in stored else False,
        }
        for value, label in NotificationType.choices
    ]


def update_preference(user, type_: str, **flags) -> NotificationPreference:
    pref, _ = NotificationPreference.objects.get_or_create(user=user, type=type_)
    for name, value in flags.items():
        setattr(pref, name, value)
    pref.save()
    return pref
