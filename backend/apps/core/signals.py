"""
Signaux techniques transverses.

`access_denied` est émis par le gestionnaire d'exceptions de l'API lorsqu'un
utilisateur authentifié se voit refuser une action (403). L'application
`accounts` s'y abonne pour l'inscrire au journal de sécurité, sans que `core`
dépende d'une application métier.
"""

from django.dispatch import Signal

# Arguments : request, view_name
access_denied = Signal()
