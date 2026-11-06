import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError

pytestmark = pytest.mark.django_db
User = get_user_model()


def test_create_user_normalizes_local_togo_number():
    user = User.objects.create_user("90 12 34 56", password="motdepasse-solide")
    assert user.phone_number == "+22890123456"
    assert user.check_password("motdepasse-solide")
    assert not user.is_staff and not user.is_superuser
    assert user.email is None


def test_password_is_never_stored_in_clear():
    user = User.objects.create_user("+22890000001", password="motdepasse-solide")
    assert "motdepasse-solide" not in user.password


def test_invalid_phone_number_is_rejected():
    with pytest.raises(ValidationError):
        User.objects.create_user("12345", password="motdepasse-solide")


def test_phone_number_is_unique():
    User.objects.create_user("+22890000002", password="x-motdepasse")
    with pytest.raises(ValidationError):
        User.objects.create_user("90000002", password="x-motdepasse")


def test_email_is_optional_but_unique_case_insensitive():
    User.objects.create_user("+22890000003", password="x-motdepasse")
    User.objects.create_user("+22890000004", password="x-motdepasse")
    User.objects.create_user("+22890000005", password="x-motdepasse", email="ama@example.tg")
    with pytest.raises((ValidationError, IntegrityError)):
        User.objects.create_user("+22890000006", password="x-motdepasse", email="AMA@example.tg")


def test_create_superuser():
    admin = User.objects.create_superuser("+22890000007", password="motdepasse-admin")
    assert admin.is_staff and admin.is_superuser
