"""
Unicité de l'adresse e-mail (décision validée du 22/12/2026) : une adresse renseignée
n'appartient qu'à un seul compte, sans tenir compte des majuscules (« Awa@Mail.ci » et
« awa@mail.ci » sont la même adresse). L'e-mail reste facultatif : une adresse vide n'est
pas concernée. Sert au « mot de passe oublié » par e-mail (envoi du code en bas de ce module).

Garde-fou en base : contrainte utilisateur_email_unique_insensible_casse.
"""
from django.core.mail import send_mail
from django.utils.translation import gettext, gettext_lazy

from apps.comptes.models.utilisateur import Utilisateur

from .exceptions import ErreurMetier

MESSAGE_EMAIL_PRIS = gettext_lazy("Cette adresse e-mail est déjà utilisée par un autre compte.")
CONTRAINTE_UNICITE = 'utilisateur_email_unique_insensible_casse'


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


def envoyer_code_reinitialisation(utilisateur, code, duree_validite):
    """
    E-mail du code de « mot de passe oublié » (décision du 22/12/2026) : le code, sa durée
    de validité, et la consigne d'ignorer le message en cas de demande non sollicitée.
    """
    minutes = int(duree_validite.total_seconds() // 60)
    corps = (
        gettext(
            "Bonjour {nom},\n\nVotre code de réinitialisation du mot de passe Hygie Sanitaire est : "
            "{code}\n\nIl est valable {minutes} minutes.\n\nSi vous n'êtes pas à l'origine de cette "
            "demande, ignorez ce message : votre mot de passe actuel reste inchangé.\n"
        ).format(nom=utilisateur.first_name or utilisateur.username, code=code, minutes=minutes)
    )
    send_mail(
        subject=gettext("Votre code de réinitialisation Hygie Sanitaire"),
        message=corps, from_email=None, recipient_list=[utilisateur.email],
    )
