"""
Règles de gestion de l'entité TypeVehicule (décision du 26/12/2026 : prix d'un lavage selon le
type de véhicule, géré dans le back-office, rien en dur dans le code).

  TV1 — un type est « proposé » s'il est actif et a un prix. Le catalogue public (affiché avant
        l'inscription, comme les zones) ne montre que les types proposés ; un administrateur
        ayant view_typevehicule les voit tous ;
  TV2 — un prix, quand il est renseigné, est strictement positif ; vide = « à définir » ; deux
        types ne peuvent pas avoir le même nom (majuscules et espaces ignorés) ;
  TV3 — un type ne se supprime pas : on le désactive. Il reste ainsi sur les véhicules, les
        abonnements et les réservations qui l'utilisent ;
  TV4 — un véhicule, un abonnement ou une réservation ne peut choisir qu'un type proposé. Un
        véhicule déjà enregistré garde son type si celui-ci est désactivé ou n'a plus de prix,
        mais il ne peut être réservé qu'une fois son type de nouveau proposé (aucun prix n'est
        inventé, y compris pour les types repris par la migration 0011, créés sans prix).
"""
from django.utils.translation import gettext

from decimal import Decimal

from apps.reservations.models import TypeVehicule

from .exceptions import ErreurMetier

PRIX_MINIMUM = Decimal('0')


def types_visibles(utilisateur):
    """TV1 : tous les types pour un administrateur habilité, les seuls types proposés sinon."""
    types = TypeVehicule.objects.order_by('nom', 'id_type_vehicule')
    if utilisateur.is_authenticated and utilisateur.has_perm('reservations.view_typevehicule'):
        return types
    return types_proposes()


def types_proposes():
    return TypeVehicule.objects.filter(actif=True, prix__isnull=False).order_by(
        'nom', 'id_type_vehicule',
    )


def valider_prix(prix):
    """TV2 : retourne le prix s'il est vide ou strictement positif, lève ErreurMetier sinon."""
    if prix is not None and prix <= PRIX_MINIMUM:
        raise ErreurMetier(gettext("Le prix doit être strictement positif."), champ='prix')
    return prix


def valider_nom(nom, *, exclure_pk=None):
    """TV2 : retourne le nom sans espaces superflus s'il n'est pas déjà pris."""
    nom = ' '.join(str(nom).split())
    if not nom:
        raise ErreurMetier(gettext("Le nom ne peut pas être vide."), champ='nom')
    doublons = TypeVehicule.objects.filter(nom__iexact=nom)
    if exclure_pk is not None:
        doublons = doublons.exclude(pk=exclure_pk)
    if doublons.exists():
        raise ErreurMetier(
            gettext("Un type de véhicule s'appelle déjà « {nom} ».").format(nom=nom), champ='nom',
        )
    return nom


def verifier_type_propose(type_vehicule, *, champ='type_vehicule'):
    """
    TV4, sur la version la plus récente du type (un administrateur a pu le désactiver ou
    changer son prix entre-temps). Retourne le type relu.
    """
    type_vehicule.refresh_from_db()
    if not type_vehicule.est_propose:
        raise ErreurMetier(
            gettext(
                "Le type de véhicule « {nom} » n'est pas proposé pour le moment."
            ).format(nom=type_vehicule.nom),
            champ=champ,
        )
    return type_vehicule
