"""
Règles de gestion de l'entité PaiementAbonnement : paiement du forfait mensuel d'un abonnement
(décision du 26/12/2026, validée). Saisie par un administrateur habilité, comme Paiement.

  PA1 — montant strictement positif ; mode parmi les moyens mobile money (RG10) ; date de
        paiement par défaut « maintenant », jamais dans le futur ;
  PA2 — le mois réglé est désigné par n'importe quelle date de ce mois d'abonnement, ramenée à
        son premier jour (services/forfaits.py, M1) ; il doit être dans la période de
        l'abonnement ;
  PA3 — un mois se règle en une ou plusieurs fois, sans que le total dépasse le prix mensuel
        figé sur l'abonnement (M3) ;
  PA4 — le premier paiement d'un mois confirme ses lavages compris encore « en attente » et
        à venir (PX4). Un lavage dont la date est passée n'est pas confirmé : il expire comme
        toute réservation non confirmée.
"""
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext

from apps.paiements.models import PaiementAbonnement
from apps.reservations.models import Abonnement, StatutReservation
from apps.reservations.services import forfaits
from apps.reservations.services import reservations as service_reservations
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.services.verrous import verrouiller_client

from . import moyens_paiement as service_moyens
from .montants import formater_montant


def paiements_abonnement_accessibles(utilisateur):
    """
    Paiements d'abonnement qu'un utilisateur a le droit de voir :
      - Client         : ceux de ses abonnements ;
      - Administrateur : tous (l'accès effectif reste soumis à view_paiementabonnement) ;
      - tout autre cas : aucun.
    """
    role = utilisateur.get_role()
    if role == 'client':
        return PaiementAbonnement.objects.filter(abonnement__client=utilisateur.client)
    if role == 'administrateur':
        return PaiementAbonnement.objects.all()
    return PaiementAbonnement.objects.none()


def abonnement_verrouille(abonnement):
    """
    Verrouille le client puis relit l'abonnement sous verrou, dans la transaction en cours (même
    ordre que la création d'une réservation). Sert aussi à la page de saisie de l'admin Django,
    qui est une seule transaction : deux saisies simultanées ne dépassent pas le forfait (PA3).
    """
    verrouiller_client(abonnement.client_id)
    return Abonnement.objects.select_for_update().get(pk=abonnement.pk)


def verifier_paiement_abonnement(*, abonnement, date_periode, montant, date_paiement=None):
    """PA1 à PA3, sans rien enregistrer. Retourne le premier jour du mois réglé."""
    if montant is None or montant <= forfaits.ZERO:
        raise ErreurMetier(gettext("Le montant doit être strictement positif."), champ='montant')
    if date_paiement is not None and date_paiement > timezone.now():
        raise ErreurMetier(
            gettext("La date de paiement ne peut pas être dans le futur."), champ='date_paiement',
        )
    debut, _ = forfaits.periode_contenant(abonnement, date_periode, champ='date_periode')
    reste = abonnement.prix_mensuel - forfaits.montant_paye_du_mois(abonnement, debut)
    if reste <= forfaits.ZERO:
        raise ErreurMetier(
            gettext("Ce mois d'abonnement est déjà entièrement payé."), champ='date_periode',
        )
    if montant > reste:
        raise ErreurMetier(
            gettext(
                "Le montant dépasse le reste à payer pour ce mois ({reste})."
            ).format(reste=formater_montant(reste)),
            champ='montant',
        )
    return debut


def _confirmer_lavages_compris(abonnement, debut):
    """PA4 : retourne les réservations confirmées."""
    _, fin = forfaits.periode_contenant(abonnement, debut)
    a_confirmer = (
        abonnement.reservations.filter(
            statut=StatutReservation.EN_ATTENTE,
            montant=forfaits.ZERO,
            date_reservation__range=(max(debut, timezone.localdate()), fin),
        )
        .order_by('date_reservation', 'creneau', 'id_reservation')
    )
    confirmees = []
    for reservation in a_confirmer:
        service_reservations.confirmer_reservation(reservation)
        confirmees.append(reservation)
    return confirmees


def enregistrer_paiement_abonnement(
    *, abonnement, date_periode, montant, mode_paiement, date_paiement=None,
):
    """
    Enregistre le paiement d'un mois d'abonnement et confirme ses lavages compris (PA4). Le
    client est verrouillé comme à la création d'une réservation : un lavage compris créé au
    même instant est soit vu ici et confirmé, soit créé après et confirmé à sa création.
    L'attribut `reservations_confirmees` du paiement retourné liste les réservations confirmées.
    """
    service_moyens.verifier_moyen_utilisable(mode_paiement)
    with transaction.atomic():
        courant = abonnement_verrouille(abonnement)
        debut = verifier_paiement_abonnement(
            abonnement=courant, date_periode=date_periode, montant=montant,
            date_paiement=date_paiement,
        )
        premier_du_mois = forfaits.montant_paye_du_mois(courant, debut) == forfaits.ZERO
        paiement = PaiementAbonnement.objects.create(
            abonnement=courant,
            debut_periode=debut,
            montant=montant,
            mode_paiement=mode_paiement,
            date_paiement=date_paiement or timezone.now(),
        )
        confirmees = _confirmer_lavages_compris(courant, debut) if premier_du_mois else []
    paiement.reservations_confirmees = confirmees
    return paiement
