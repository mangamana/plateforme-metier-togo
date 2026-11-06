from django.contrib.auth.base_user import BaseUserManager

from .validators import normalize_phone_number


class UserManager(BaseUserManager):
    """Gestionnaire d'utilisateurs identifiés par leur numéro de téléphone."""

    use_in_migrations = True

    def _create_user(self, phone_number, password, **extra_fields):
        if not phone_number:
            raise ValueError("Le numéro de téléphone est obligatoire.")
        phone_number = normalize_phone_number(phone_number)
        email = extra_fields.pop("email", None)
        user = self.model(
            phone_number=phone_number,
            email=self.normalize_email(email).lower() if email else None,
            **extra_fields,
        )
        user.set_password(password)
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_user(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone_number, password, **extra_fields)

    def create_superuser(self, phone_number, password=None, **extra_fields):
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        if not password:
            raise ValueError("Un super-administrateur doit avoir un mot de passe.")
        return self._create_user(phone_number, password, **extra_fields)
