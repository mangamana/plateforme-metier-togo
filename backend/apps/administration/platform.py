"""Lecture des paramètres modifiables depuis le Super Dashboard, avec repli sur l'environnement."""

from django.conf import settings

from .models import PlatformSetting


def training_requires_approval() -> bool:
    configured = PlatformSetting.load().require_training_approval
    return settings.TRAINING_REQUIRE_APPROVAL if configured is None else configured


def job_requires_approval() -> bool:
    configured = PlatformSetting.load().require_job_approval
    return settings.JOBS_REQUIRE_APPROVAL if configured is None else configured
