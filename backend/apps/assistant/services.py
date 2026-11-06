"""
Recherche en langage naturel, recommandations et assistant (phase 8).

La recherche et les recommandations travaillent UNIQUEMENT sur les données réelles et publiques de la plateforme :
elles ne dépendent d'aucun fournisseur d'IA et ne fabriquent aucun résultat. L'assistant conversationnel et l'aide à la
rédaction exigent un fournisseur configuré ; il leur est fourni uniquement des extraits publics (jamais de téléphone,
d'e-mail ni de document privé).
"""

import re
import unicodedata

from django.db.models import Case, IntegerField, Q, Value, When

from apps.jobs.models import Opportunity
from apps.marketplace.models import Listing
from apps.profiles.models import ProfessionalProfile
from apps.training.models import Training

from . import providers

STOPWORDS = set(
    "je tu il elle on nous vous ils elles le la les un une des du de d l a au aux et ou en dans sur pour par avec sans "
    "que qui quoi dont est suis sont etre avoir ai as avons cherche chercher cherchons veux voudrais voudrions besoin "
    "recherche trouver trouve trouvez moi mon ma mes ton ta tes son sa ses ce cet cette ces ici pres proche quelqu "
    "quelquun un_peu tres plus moins svp s'il merci bonjour salut pouvez peut peux faut falloir".split()
)
HINTS = {
    "trainings": {"formation", "formations", "apprendre", "cours", "stage", "apprentissage", "former", "atelier"},
    "jobs": {
        "emploi",
        "emplois",
        "travail",
        "recrute",
        "recrutement",
        "poste",
        "cdi",
        "cdd",
        "offre",
        "offres",
        "mission",
    },
    "listings": {"louer", "location", "vendre", "vente", "acheter", "achat", "materiel", "outil", "outils", "machine"},
    "professionals": {"artisan", "professionnel", "professionnels", "prestataire", "ouvrier"},
}
PER_SOURCE = 6
MAX_KEYWORDS = 8


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def keywords(query: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", _plain(query))
    seen: list[str] = []
    for token in tokens:
        if len(token) < 3 or token in STOPWORDS or token in seen:
            continue
        seen.append(token)
    return seen[:MAX_KEYWORDS]


def _scored(queryset, fields: tuple[str, ...], words: list[str]):
    """Classe par nombre de mots-clés trouvés (insensible aux accents et à la casse) ; exclut les non-correspondants."""
    if not words:
        return queryset.none()
    score = Value(0, output_field=IntegerField())
    condition = Q()
    expressions = []
    for word in words:
        match = Q()
        for field in fields:
            match |= Q(**{f"{field}__unaccent__icontains": word})
        condition |= match
        expressions.append(Case(When(match, then=Value(1)), default=Value(0), output_field=IntegerField()))
    for expression in expressions:
        score = score + expression
    return queryset.filter(condition).annotate(score=score).order_by("-score")


def _professional_card(profile: ProfessionalProfile) -> dict:
    user = profile.user
    return {
        "type": "professional",
        "id": str(profile.pk),
        "title": f"{user.first_name} {user.last_name}".strip() or "Professionnel",
        "subtitle": profile.professional_title or (profile.main_profession.name if profile.main_profession_id else ""),
        "link": f"/professionnels/{profile.slug}",
    }


def _opportunity_card(item: Opportunity) -> dict:
    return {
        "type": "mission" if item.kind == Opportunity.Kind.MISSION else "job",
        "id": str(item.pk),
        "title": item.title,
        "subtitle": item.get_opportunity_type_display(),
        "link": f"/{'missions' if item.kind == Opportunity.Kind.MISSION else 'emplois'}/{item.pk}",
    }


def _training_card(item: Training) -> dict:
    return {
        "type": "training",
        "id": str(item.pk),
        "title": item.title,
        "subtitle": item.get_modality_display(),
        "link": f"/formations/{item.pk}",
    }


def _listing_card(item: Listing) -> dict:
    return {
        "type": "listing",
        "id": str(item.pk),
        "title": item.title,
        "subtitle": f"{item.get_kind_display()} · {item.price} FCFA",
        "link": f"/marketplace/{item.pk}",
    }


def _published_profiles():
    return ProfessionalProfile.objects.filter(visibility_status="PUBLISHED").select_related("user", "main_profession")


def search(query: str) -> dict:
    """Recherche en langage naturel : mots-clés extraits de la phrase, puis recherche sur les données réelles."""
    words = keywords(query)
    plain = set(re.findall(r"[a-z0-9]+", _plain(query)))
    wanted = {source for source, hints in HINTS.items() if plain & hints} or set(HINTS)
    results: dict[str, list[dict]] = {key: [] for key in HINTS}
    if "professionals" in wanted:
        queryset = _scored(
            _published_profiles(),
            ("professional_title", "short_description", "biography", "main_profession__name"),
            words,
        )
        results["professionals"] = [_professional_card(p) for p in queryset[:PER_SOURCE]]
    if "jobs" in wanted:
        queryset = _scored(
            Opportunity.objects.filter(status=Opportunity.Status.PUBLISHED), ("title", "description"), words
        )
        results["jobs"] = [_opportunity_card(o) for o in queryset[:PER_SOURCE]]
    if "trainings" in wanted:
        queryset = _scored(
            Training.objects.filter(status__in=Training.PUBLIC_STATUSES), ("title", "description"), words
        )
        results["trainings"] = [_training_card(t) for t in queryset[:PER_SOURCE]]
    if "listings" in wanted:
        queryset = _scored(
            Listing.objects.filter(status=Listing.Status.PUBLISHED), ("title", "description", "category__name"), words
        )
        results["listings"] = [_listing_card(item) for item in queryset[:PER_SOURCE]]
    return {
        "query": query,
        "interpreted": {"mode": "keywords", "keywords": words, "sources": sorted(wanted)},
        "results": results,
        "total": sum(len(v) for v in results.values()),
    }


def recommendations(user) -> dict:
    """Recommandations fondées sur le métier et les catégories du profil ; à défaut, les dernières publications."""
    profile = getattr(user, "professional_profile", None)
    categories: set[int] = set()
    reasons: list[str] = []
    if profile is not None and profile.main_profession_id:
        categories.add(profile.main_profession.category_id)
        reasons.append(f"Votre métier principal : {profile.main_profession.name}")
        for other in profile.other_professions.all():
            categories.add(other.category_id)
    offers = Opportunity.objects.filter(status=Opportunity.Status.PUBLISHED)
    trainings = Training.objects.filter(status__in=Training.PUBLIC_STATUSES)
    listings = Listing.objects.filter(status=Listing.Status.PUBLISHED).exclude(owner=user)
    if categories:
        offers = offers.filter(category_id__in=categories)
        trainings = trainings.filter(category_id__in=categories)
        listings = listings.filter(category_id__in=categories)
    else:
        reasons.append("Complétez votre profil professionnel pour des recommandations personnalisées.")
    return {
        "personalized": bool(categories),
        "reasons": reasons,
        "jobs": [_opportunity_card(o) for o in offers.order_by("-created_at")[:PER_SOURCE]],
        "trainings": [_training_card(t) for t in trainings.order_by("-created_at")[:PER_SOURCE]],
        "listings": [_listing_card(item) for item in listings.order_by("-created_at")[:PER_SOURCE]],
    }


SYSTEM_ASSISTANT = (
    "Tu es l'assistant de la plateforme Artimets (métiers, formations, emplois et petites annonces au Togo). "
    "Réponds en français, simplement et brièvement. Appuie-toi UNIQUEMENT sur les extraits de données fournis ; "
    "si l'information n'y figure pas, dis-le clairement et propose d'utiliser la recherche. N'invente jamais d'offre, "
    "de prix, de personne ou de lien. Ne demande aucune donnée personnelle ni information de paiement."
)


def _context_text(found: dict) -> str:
    lines = []
    labels = {
        "professionals": "Professionnels",
        "jobs": "Offres et missions",
        "trainings": "Formations",
        "listings": "Annonces",
    }
    for key, cards in found["results"].items():
        for card in cards:
            lines.append(f"[{labels[key]}] {card['title']} — {card['subtitle']} (lien : {card['link']})")
    return "\n".join(lines) or "(aucun résultat correspondant dans la plateforme)"


def assistant_reply(message: str, history: list[dict]) -> dict:
    found = search(message)
    system = f"{SYSTEM_ASSISTANT}\n\nExtraits de la plateforme pour cette question :\n{_context_text(found)}"
    turns = [
        {"role": turn["role"], "content": str(turn["content"])[:1000]}
        for turn in history[-8:]
        if turn.get("role") in ("user", "assistant") and turn.get("content")
    ]
    turns.append({"role": "user", "content": message[:1500]})
    answer = providers.complete(system, turns)
    return {"answer": answer, "sources": found["results"]}


WRITING_KINDS = {
    "listing": "une annonce de vente ou de location de matériel",
    "offer": "une offre d'emploi ou de mission",
    "bio": "une présentation de profil professionnel",
    "training": "la description d'une formation",
}


def writing_help(kind: str, text: str, instruction: str = "") -> str:
    system = (
        f"Tu aides à rédiger {WRITING_KINDS[kind]} en français clair et professionnel. Améliore le texte fourni sans "
        "ajouter de fait, de prix, de date, de diplôme ou de coordonnée qui n'y figure pas. Réponds uniquement par le "
        "texte proposé."
    )
    prompt = text[:3000] + (f"\n\nConsigne : {instruction[:300]}" if instruction else "")
    return providers.complete(system, [{"role": "user", "content": prompt}], max_tokens=900)
