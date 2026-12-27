"""
Numéros de téléphone (décisions du 26/12/2026).

  T1 — un numéro n'appartient qu'à un seul compte, tous rôles confondus (client, agent, chef
       d'équipe) ; il sert aussi d'identifiant de connexion (services/connexion.py).
  T2 — v1 : numéros ivoiriens seulement. On accepte « 07 07 12 34 56 », « 0707123456 »,
       « +225 07 07 12 34 56 » ou « 00225… », et on enregistre toujours +225 suivi des
       10 chiffres. Les numéros étrangers viendront en v2 : seul ce module changera.
  T3 — le téléphone est obligatoire pour un Client et un Agent, facultatif pour un
       Administrateur ; une valeur vide veut dire « pas de numéro ».

Garde-fous en base : contraintes utilisateur_telephone_unique et utilisateur_telephone_format
(format international générique, pour ne pas bloquer la v2).
"""
import re

from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy

from apps.comptes.models.utilisateur import Utilisateur

from . import emails as service_emails
from .exceptions import ErreurMetier

INDICATIF_CI = '+225'
_NUMERO_NATIONAL = re.compile(r'[02][0-9]{9}')
_SEPARATEURS = re.compile(r'[\s.\-()/]')

MESSAGE_FORMAT = gettext_lazy("Numéro ivoirien attendu : 10 chiffres, par exemple 07 07 12 34 56.")
MESSAGE_ETRANGER = gettext_lazy("Seuls les numéros ivoiriens (+225) sont acceptés pour le moment.")
MESSAGE_VIDE = gettext_lazy("Le téléphone est obligatoire.")
MESSAGE_TELEPHONE_PRIS = gettext_lazy(
    "Ce numéro de téléphone est déjà utilisé par un autre compte."
)
CONTRAINTE_UNICITE = 'utilisateur_telephone_unique'


def normaliser_telephone(valeur):
    """T2 : numéro au format +225XXXXXXXXXX, ou ErreurMetier (champ telephone)."""
    texte = _SEPARATEURS.sub('', str(valeur or '').strip())
    if not texte:
        raise ErreurMetier(MESSAGE_VIDE, champ='telephone')
    if texte.startswith('+'):
        if not texte.startswith(INDICATIF_CI):
            raise ErreurMetier(MESSAGE_ETRANGER, champ='telephone')
        texte = texte[len(INDICATIF_CI):]
    elif texte.startswith('00'):
        if not texte.startswith('00225'):
            raise ErreurMetier(MESSAGE_ETRANGER, champ='telephone')
        texte = texte[len('00225'):]
    elif texte.startswith('225') and len(texte) == 13:
        texte = texte[len('225'):]
    if not _NUMERO_NATIONAL.fullmatch(texte):
        raise ErreurMetier(MESSAGE_FORMAT, champ='telephone')
    return INDICATIF_CI + texte


def est_un_telephone(valeur):
    """Vrai si la valeur se lit comme un numéro accepté (sert à reconnaître un identifiant)."""
    try:
        normaliser_telephone(valeur)
    except ErreurMetier:
        return False
    return True


def verifier_telephone_disponible(telephone, utilisateur=None):
    """
    T1 : refuse un numéro (déjà normalisé) porté par un autre compte. `utilisateur` : le
    compte modifié, exclu de la recherche (il garde son numéro).
    """
    autres = Utilisateur.objects.filter(telephone=telephone)
    if utilisateur is not None:
        autres = autres.exclude(pk=utilisateur.pk)
    if autres.exists():
        raise ErreurMetier(MESSAGE_TELEPHONE_PRIS, champ='telephone')


def telephone_valide_et_libre(valeur, utilisateur=None):
    """Normalise puis vérifie la disponibilité ; renvoie le numéro à enregistrer."""
    telephone = normaliser_telephone(valeur)
    verifier_telephone_disponible(telephone, utilisateur)
    return telephone


def erreur_d_unicite(erreur):
    """
    Traduit une violation d'unicité en base (deux comptes enregistrés en même temps avec le
    même numéro ou la même adresse) en refus lisible, rattaché au bon champ. Toute autre
    erreur d'intégrité est relancée telle quelle : elle ne doit pas passer pour un doublon.
    """
    if CONTRAINTE_UNICITE in str(erreur):
        return ErreurMetier(MESSAGE_TELEPHONE_PRIS, champ='telephone')
    if service_emails.CONTRAINTE_UNICITE in str(erreur):
        return ErreurMetier(service_emails.MESSAGE_EMAIL_PRIS, champ='email')
    raise erreur


def changer_telephone(utilisateur, valeur):
    """Nouveau numéro d'un compte (gestion des utilisateurs par l'Administrateur)."""
    telephone = telephone_valide_et_libre(valeur, utilisateur)
    if telephone == utilisateur.telephone:
        return utilisateur
    utilisateur.telephone = telephone
    try:
        with transaction.atomic():
            utilisateur.save(update_fields=['telephone'])
    except IntegrityError as erreur:
        raise erreur_d_unicite(erreur)
    return utilisateur
