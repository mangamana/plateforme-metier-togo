import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings

BACKEND_DIR = Path(__file__).resolve().parents[3]
STRONG_TEST_KEY = secrets.token_urlsafe(64)  # générée à chaque exécution, jamais stockée


def test_localisation_defaults():
    assert settings.LANGUAGE_CODE == "fr"
    assert settings.TIME_ZONE == "Africa/Lome"
    assert settings.USE_TZ is True


def test_api_is_secure_by_default():
    assert settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] == ["rest_framework.permissions.IsAuthenticated"]


def test_custom_user_model():
    assert settings.AUTH_USER_MODEL == "accounts.User"


# Valeurs de production valides ; chaque test en modifie une pour vérifier le refus.
PRODUCTION_ENV = {
    "DJANGO_DEBUG": "False",
    "DJANGO_ALLOWED_HOSTS": "plateforme.example",
    "SMS_BACKEND": "apps.core.sms.DisabledSmsBackend",
    "OTP_DEV_EXPOSE_CODE": "False",
    "AUTH_COOKIE_SECURE": "True",
}


def run_production_check(extra_env):
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": STRONG_TEST_KEY,
        **PRODUCTION_ENV,
        **extra_env,
    }
    return subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_production_settings_pass_deploy_checks():
    result = run_production_check({})
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("override", "expected_message"),
    [
        ({"DJANGO_DEBUG": "True"}, "DJANGO_DEBUG doit être False"),
        ({"SMS_BACKEND": "apps.core.sms.SimulatedSmsBackend"}, "fournisseur SMS simulé est interdit"),
        ({"OTP_DEV_EXPOSE_CODE": "True"}, "OTP_DEV_EXPOSE_CODE doit être False"),
        ({"AUTH_COOKIE_SECURE": "False"}, "AUTH_COOKIE_SECURE doit être True"),
    ],
)
def test_production_refuses_unsafe_configuration(override, expected_message):
    result = run_production_check(override)
    assert result.returncode != 0
    assert expected_message in result.stderr
