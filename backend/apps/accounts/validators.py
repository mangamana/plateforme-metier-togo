"""
Numéros de téléphone : normalisation et validation au format international E.164.

La bibliothèque `phonenumbers` (métadonnées officielles des plans de numérotation)
vérifie que le numéro existe pour le pays concerné. Un numéro saisi sans indicatif
est interprété comme togolais (+228).
"""

import re

import phonenumbers
from django.core.exceptions import ValidationError

DEFAULT_REGION = "TG"
_SEPARATORS = re.compile(r"[\s.\-()]")


def normalize_phone_number(value: str, default_region: str = DEFAULT_REGION) -> str:
    """
    Retourne le numéro au format E.164 (+22890123456) lorsqu'il peut être interprété,
    sinon la saisie nettoyée (la validation signalera alors l'erreur).
    """
    cleaned = _SEPARATORS.sub("", str(value or ""))
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
    except phonenumbers.NumberParseException:
        return cleaned
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def validate_e164(value: str) -> None:
    message = "Numéro de téléphone invalide. Format attendu : +228XXXXXXXX."
    if not value or not value.startswith("+"):
        raise ValidationError(message, code="invalid_phone_number")
    try:
        parsed = phonenumbers.parse(value, None)
    except phonenumbers.NumberParseException as exc:
        raise ValidationError(message, code="invalid_phone_number") from exc
    if (
        not phonenumbers.is_valid_number(parsed)
        or phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164) != value
    ):
        raise ValidationError(message, code="invalid_phone_number")
