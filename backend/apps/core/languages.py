"""
Langues de la plateforme. Le français est la langue de référence et la langue de repli.

Les langues locales sont PRÉPARÉES (choix de langue, architecture de traduction, repli sur le français) mais aucune
traduction n'est inventée : un texte absent du dictionnaire d'une langue s'affiche en français jusqu'à ce que des
traducteurs fournissent les chaînes (voir docs/phase-8.md).
"""

LANGUAGES = [
    ("fr", "Français"),
    ("ee", "Éwé"),
    ("gej", "Mina (gen)"),
    ("kbp", "Kabyè"),
]
DEFAULT_LANGUAGE = "fr"
