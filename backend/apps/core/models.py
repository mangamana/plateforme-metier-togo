"""Modèles abstraits réutilisés par les applications métier."""

import uuid

from django.db import models


class TimeStampedModel(models.Model):
    """Ajoute les dates de création et de dernière modification."""

    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True


class UUIDPrimaryKeyModel(models.Model):
    """Clé primaire UUID : évite l'énumération des identifiants exposés (DT-04)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True
