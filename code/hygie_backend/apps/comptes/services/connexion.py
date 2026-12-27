"""
Connexion avec un seul identifiant (décision du 26/12/2026).

  C1 — l'utilisateur saisit son téléphone, son e-mail ou son nom d'utilisateur dans un même
       champ ; le compte est retrouvé ici, le mot de passe est vérifié par
       apps/comptes/backends.py (API et back-office).
  C2 — ordre de lecture : une valeur avec « @ » est cherchée comme e-mail (sans tenir compte
       des majuscules), un numéro accepté comme téléphone ; à défaut, comme nom
       d'utilisateur, pour que les comptes existants continuent de se connecter.
  C3 — un nouveau nom d'utilisateur ne peut être ni un numéro de téléphone ni une adresse
       e-mail : un identifiant désigne toujours un seul compte.
  C4 — après CONNEXION_ECHECS_MAX mots de passe faux pour un même identifiant, la connexion
       est refusée pendant CONNEXION_BLOCAGE_MINUTES, même avec le bon mot de passe : un
       numéro de téléphone se devine plus vite qu'un nom d'utilisateur. Une connexion
       réussie remet le compteur à zéro. Compteur gardé dans le cache par défaut.
"""
import hashlib

from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext_lazy

from apps.comptes.models.utilisateur import Utilisateur

from . import telephones as service_telephones
from .exceptions import ErreurMetier

MESSAGE_TROP_D_ECHECS = gettext_lazy(
    "Trop de tentatives de connexion avec un mot de passe incorrect. Réessayez plus tard."
)
MESSAGE_NOM_AMBIGU = gettext_lazy(
    "Le nom d'utilisateur ne peut être ni un numéro de téléphone ni une adresse e-mail."
)


def trouver_utilisateur(identifiant):
    """C1, C2 : le compte désigné par l'identifiant, ou None."""
    texte = str(identifiant or '').strip()
    if not texte:
        return None
    trouve = None
    if '@' in texte:
        trouve = Utilisateur.objects.filter(email__iexact=texte).first()
    elif service_telephones.est_un_telephone(texte):
        trouve = Utilisateur.objects.filter(
            telephone=service_telephones.normaliser_telephone(texte),
        ).first()
    return trouve or Utilisateur.objects.filter(username=texte).first()


def _cle_echecs(identifiant):
    """C4 : même compteur pour toutes les écritures d'un numéro ou d'une adresse."""
    texte = str(identifiant or '').strip()
    if service_telephones.est_un_telephone(texte):
        texte = service_telephones.normaliser_telephone(texte)
    return 'connexion-echecs:' + hashlib.sha256(texte.lower().encode()).hexdigest()


def connexion_bloquee(identifiant):
    """C4 : trop de mots de passe faux récents pour cet identifiant."""
    return cache.get(_cle_echecs(identifiant), 0) >= settings.CONNEXION_ECHECS_MAX


def noter_echec(identifiant):
    """C4 : la fenêtre court depuis le premier échec."""
    cle = _cle_echecs(identifiant)
    cache.add(cle, 0, timeout=settings.CONNEXION_BLOCAGE_MINUTES * 60)
    try:
        cache.incr(cle)
    except ValueError:  # clé expirée entre add et incr
        cache.set(cle, 1, timeout=settings.CONNEXION_BLOCAGE_MINUTES * 60)


def effacer_echecs(identifiant):
    cache.delete(_cle_echecs(identifiant))


def verifier_nom_utilisateur(username):
    """C3, à la création d'un compte."""
    texte = str(username or '').strip()
    if '@' in texte or service_telephones.est_un_telephone(texte):
        raise ErreurMetier(MESSAGE_NOM_AMBIGU, champ='username')
