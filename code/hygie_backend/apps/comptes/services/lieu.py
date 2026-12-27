"""
Règles communes au lieu d'un lavage (décision du 22/12/2026, validée) : un repère en texte
libre (rue, portail, bâtiment...) et une position GPS facultative. Le lieu est figé sur
chaque réservation (app reservations) ; le profil Client garde le dernier lieu utilisé pour
le pré-remplir.

Ces règles vivent dans comptes, car comptes ne dépend d'aucune autre app et reservations
dépend déjà de comptes.
"""
from django.utils.translation import gettext

from .exceptions import ErreurMetier

REPERE_LONGUEUR_MAX = 500
LATITUDE_MAX = 90
LONGITUDE_MAX = 180


def verifier_coordonnees(latitude, longitude):
    """
    Position GPS : les deux coordonnées ensemble ou aucune ; latitude entre -90 et 90,
    longitude entre -180 et 180.
    """
    if (latitude is None) != (longitude is None):
        raise ErreurMetier(
            gettext("La latitude et la longitude vont ensemble : indiquez les deux ou aucune."),
            champ='longitude' if longitude is None else 'latitude',
        )
    if latitude is not None and not -LATITUDE_MAX <= latitude <= LATITUDE_MAX:
        raise ErreurMetier(
            gettext("La latitude doit être comprise entre -90 et 90."), champ='latitude',
        )
    if longitude is not None and not -LONGITUDE_MAX <= longitude <= LONGITUDE_MAX:
        raise ErreurMetier(
            gettext("La longitude doit être comprise entre -180 et 180."), champ='longitude',
        )


def normaliser_repere(repere):
    """Repère sans espaces superflus ; chaîne vide si absent."""
    return (repere or '').strip()
