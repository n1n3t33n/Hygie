"""
Règles de gestion de l'entité Tarif (cas d'utilisation « Gérer les tarifs », séquence P7).

Décisions appliquées (22/12/2026, provisoires) :
  T1 — le catalogue des tarifs actifs est public (affiché avant l'inscription, comme les zones) ;
       les tarifs désactivés ne sont visibles que des administrateurs ayant view_tarif ;
  T2 — un prix est strictement positif ;
  T3 — un tarif ne se supprime pas : on le désactive (actif = False), pour garder la trace
       des prix pratiqués.
"""
from django.utils.translation import gettext

from decimal import Decimal

from apps.paiements.models import Tarif
from apps.reservations.services.exceptions import ErreurMetier

PRIX_MINIMUM = Decimal('0')


def tarifs_visibles(utilisateur):
    """T1 : tous les tarifs pour un administrateur habilité, les seuls tarifs actifs sinon."""
    tarifs = Tarif.objects.order_by('prix', 'nom', 'id_tarif')
    if utilisateur.is_authenticated and utilisateur.has_perm('paiements.view_tarif'):
        return tarifs
    return tarifs.filter(actif=True)


def valider_prix(prix):
    """T2 : retourne le prix s'il est strictement positif, lève ErreurMetier sinon."""
    if prix <= PRIX_MINIMUM:
        raise ErreurMetier(gettext("Le prix doit être strictement positif."), champ='prix')
    return prix
