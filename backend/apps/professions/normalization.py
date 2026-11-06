import unicodedata


def normalize_label(value: str) -> str:
    """« Soudure  à l'Arc » → « soudure a l'arc » : comparaison sans casse, accents ni espaces multiples."""
    decomposed = unicodedata.normalize("NFKD", " ".join(value.split()))
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()
