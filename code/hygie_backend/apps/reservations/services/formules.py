"""
Règles de gestion de l'entité FormuleAbonnement (décision du 26/12/2026 : forfait mensuel,
formules libres gérées dans le back-office, rien en dur dans le code).

  F1 — le catalogue public ne montre que les formules actives ; un administrateur ayant
       view_formuleabonnement les voit toutes ;
  F2 — une formule compte au moins un lavage par mois ; sa remise va de 0 à moins de 100 % ;
       deux formules ne peuvent pas avoir le même nom (majuscules et espaces ignorés) ;
  F3 — prix mensuel = lavages par mois × prix du type de véhicule × (1 − remise), arrondi au
       franc CFA le plus proche (le FCFA n'a pas de subdivision) ;
  F4 — une formule ne se supprime pas : on la désactive ; seule une formule active peut être
       souscrite.
"""
from django.utils.translation import gettext

from decimal import ROUND_HALF_UP, Decimal

from apps.reservations.models import FormuleAbonnement

from .exceptions import ErreurMetier

LAVAGES_MINIMUM = 1
REMISE_MAXIMUM = Decimal('100')  # exclue
CENT = Decimal('100')
FRANC = Decimal('1')


def formules_visibles(utilisateur):
    """F1."""
    formules = FormuleAbonnement.objects.order_by('lavages_par_mois', 'nom', 'id_formule')
    if utilisateur.is_authenticated and utilisateur.has_perm('reservations.view_formuleabonnement'):
        return formules
    return formules.filter(actif=True)


def valider_nom(nom, *, exclure_pk=None):
    """F2 : retourne le nom sans espaces superflus s'il n'est pas déjà pris."""
    nom = ' '.join(str(nom).split())
    if not nom:
        raise ErreurMetier(gettext("Le nom ne peut pas être vide."), champ='nom')
    doublons = FormuleAbonnement.objects.filter(nom__iexact=nom)
    if exclure_pk is not None:
        doublons = doublons.exclude(pk=exclure_pk)
    if doublons.exists():
        raise ErreurMetier(
            gettext("Une formule s'appelle déjà « {nom} ».").format(nom=nom), champ='nom',
        )
    return nom


def valider_lavages_par_mois(valeur):
    """F2."""
    if valeur < LAVAGES_MINIMUM:
        raise ErreurMetier(
            gettext(
                "Une formule compte au moins {minimum} lavage par mois."
            ).format(minimum=LAVAGES_MINIMUM),
            champ='lavages_par_mois',
        )
    return valeur


def valider_remise(valeur):
    """F2."""
    if valeur < 0 or valeur >= REMISE_MAXIMUM:
        raise ErreurMetier(
            gettext("La remise doit être comprise entre 0 et 100 % (100 exclu)."), champ='remise',
        )
    return valeur


def calculer_prix_mensuel(*, lavages_par_mois, remise, prix_lavage):
    """F3 : par exemple 4 lavages, remise 15 %, lavage à 5 000 FCFA -> 17 000 FCFA."""
    brut = Decimal(lavages_par_mois) * prix_lavage * (CENT - remise) / CENT
    return brut.quantize(FRANC, rounding=ROUND_HALF_UP)


def verifier_formule_active(formule):
    """F4, sur la version la plus récente de la formule. Retourne la formule relue."""
    formule.refresh_from_db()
    if not formule.actif:
        raise ErreurMetier(
            gettext(
                "La formule « {nom} » n'est plus proposée."
            ).format(nom=formule.nom), champ='formule',
        )
    return formule
