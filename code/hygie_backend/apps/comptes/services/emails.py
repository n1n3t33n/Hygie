"""
Unicité de l'adresse e-mail (décision validée du 22/12/2026) : une adresse renseignée
n'appartient qu'à un seul compte, sans tenir compte des majuscules (« Awa@Mail.ci » et
« awa@mail.ci » sont la même adresse). L'e-mail reste facultatif : une adresse vide n'est
pas concernée. Prépare le « mot de passe oublié » par e-mail.

Garde-fou en base : contrainte utilisateur_email_unique_insensible_casse.
"""
from apps.comptes.models.utilisateur import Utilisateur

from .exceptions import ErreurMetier

MESSAGE_EMAIL_PRIS = "Cette adresse e-mail est déjà utilisée par un autre compte."


def normaliser_email(email):
    """Adresse sans espaces superflus ; chaîne vide si absente."""
    return (email or '').strip()


def verifier_email_disponible(email, utilisateur=None):
    """
    Refuse une adresse déjà portée par un autre compte (insensible à la casse).
    `utilisateur` : le compte modifié, exclu de la recherche (il garde son adresse).
    """
    email = normaliser_email(email)
    if not email:
        return
    autres = Utilisateur.objects.filter(email__iexact=email)
    if utilisateur is not None:
        autres = autres.exclude(pk=utilisateur.pk)
    if autres.exists():
        raise ErreurMetier(MESSAGE_EMAIL_PRIS, champ='email')
