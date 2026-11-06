"""
Calcul centralisé et transparent de la complétion d'un profil professionnel.

Chaque critère a un poids ; le total vaut 100. Le détail est renvoyé par l'API afin que
le professionnel sache exactement ce qui manque (docs/profiles.md § Complétion).

Règles :
- les informations facultatives par nature (tarifs, coordonnées publiques, site web)
  ne comptent pas : elles ne doivent jamais être obligatoires ;
- une qualification compte comme « parcours renseigné », qu'elle soit vérifiée ou non :
  la complétion mesure le remplissage du profil, PAS sa vérification ;
- seules les réalisations publiques comptent pour le portfolio.
"""

from dataclasses import asdict, dataclass

BIOGRAPHY_MIN_LENGTH = 50


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    weight: int
    done: bool


def completion_criteria(profile) -> list[Criterion]:
    from apps.portfolios.models import PortfolioItem  # import local : évite un cycle entre applications

    return [
        Criterion(
            "presentation",
            "Intitulé professionnel et description courte",
            10,
            bool(profile.professional_title.strip() and profile.short_description.strip()),
        ),
        Criterion(
            "biography",
            f"Présentation détaillée ({BIOGRAPHY_MIN_LENGTH} caractères minimum)",
            10,
            len(profile.biography.strip()) >= BIOGRAPHY_MIN_LENGTH,
        ),
        Criterion("photo", "Photo de profil", 10, bool(profile.profile_photo)),
        Criterion("main_profession", "Métier principal", 15, profile.main_profession_id is not None),
        Criterion("skills", "Au moins une compétence", 15, profile.skills.exists()),
        Criterion(
            "background",
            "Au moins une expérience ou qualification",
            10,
            profile.experiences.exists() or profile.qualifications.exists(),
        ),
        Criterion("languages", "Au moins une langue parlée", 5, profile.languages.exists()),
        Criterion("location", "Localisation (au moins la région)", 10, profile.region_id is not None),
        Criterion("availability", "Disponibilité renseignée", 5, profile.availability_updated_at is not None),
        Criterion(
            "portfolio",
            "Au moins une réalisation publique",
            10,
            profile.portfolio_items.filter(visibility_status=PortfolioItem.Visibility.PUBLIC).exists(),
        ),
    ]


def compute_completion(profile) -> tuple[int, list[dict]]:
    criteria = completion_criteria(profile)
    assert sum(c.weight for c in criteria) == 100, "les poids doivent totaliser 100"
    return sum(c.weight for c in criteria if c.done), [asdict(c) for c in criteria]


def refresh_completion(profile) -> int:
    """Recalcule et enregistre le pourcentage (appelé après chaque modification du profil)."""
    percentage, _ = compute_completion(profile)
    if percentage != profile.profile_completion_percentage:
        profile.profile_completion_percentage = percentage
        profile.save(update_fields=["profile_completion_percentage", "updated_at"])
    return percentage
