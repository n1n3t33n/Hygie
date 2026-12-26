"""
Règles de gestion de l'entité Paiement (séquence P4, RG10). Saisie manuelle par un
administrateur habilité tant que l'intégration mobile money n'existe pas.

Décisions appliquées (22/12/2026, provisoires) :
  P1 — montant strictement positif ; mode parmi Wave, Orange Money, MTN Money (RG10, imposé
       par le modèle) ; date de paiement par défaut « maintenant », jamais dans le futur ;
  P2 — plusieurs paiements par réservation (acompte libre puis solde). Décision du 26/12/2026
       (validée), qui remplace celle du 07/09/2026 : le total des paiements ne dépasse jamais
       le montant figé de la réservation (prix de son type de véhicule) ; un lavage compris
       dans un abonnement (montant 0) n'accepte aucun paiement : c'est le mois d'abonnement
       qui se paie (services/paiements_abonnement.py). Les remboursements ne sont pas déduits
       du total payé : ils ne rouvrent pas le droit de payer ;
  P3 — une réservation annulée n'accepte aucun paiement (remboursements enregistrés hors application : services/remboursements.py) ;
       une réservation terminée en accepte encore (solde réglé après le lavage) ;
  P4 — le paiement d'une réservation « en attente » la confirme, dans la même transaction.
       Si elle ne peut plus être confirmée (date dépassée), le paiement est refusé et rien
       n'est enregistré. L'administrateur peut toujours confirmer sans paiement.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext

from apps.paiements.models import Paiement
from apps.reservations.models import Reservation, StatutReservation
from apps.reservations.services import reservations as service_reservations
from apps.reservations.services.exceptions import ErreurMetier

from . import moyens_paiement as service_moyens
from .montants import formater_montant

MONTANT_MINIMUM = Decimal('0')


def montant_deja_paye(reservation):
    """Somme des paiements reçus pour la réservation (P2)."""
    return reservation.paiements.aggregate(total=Sum('montant'))['total'] or MONTANT_MINIMUM


def _verifier_plafond(reservation, montant):
    """P2 : le paiement ne fait pas dépasser le montant de la réservation."""
    if reservation.montant == MONTANT_MINIMUM:
        raise ErreurMetier(
            gettext(
                "Ce lavage est compris dans l'abonnement : il n'y a rien à payer sur la "
                "réservation."
            ),
            champ='reservation',
        )
    reste = reservation.montant - montant_deja_paye(reservation)
    if reste <= MONTANT_MINIMUM:
        raise ErreurMetier(
            gettext("Cette réservation est déjà entièrement payée."), champ='reservation',
        )
    if montant > reste:
        raise ErreurMetier(
            gettext(
                "Le montant dépasse le reste à payer ({reste})."
            ).format(reste=formater_montant(reste)), champ='montant',
        )


def paiements_accessibles(utilisateur):
    """
    Paiements qu'un utilisateur a le droit de voir :
      - Client         : ceux de ses réservations ;
      - Administrateur : tous (l'accès effectif reste soumis à view_paiement) ;
      - tout autre cas : aucun.
    """
    role = utilisateur.get_role()
    if role == 'client':
        queryset = Paiement.objects.filter(reservation__client=utilisateur.client)
    elif role == 'administrateur':
        queryset = Paiement.objects.all()
    else:
        return Paiement.objects.none()
    # Décision du 22/12/2026 : montant déjà remboursé, calculé en une requête (pas de N+1).
    return queryset.annotate(
        montant_rembourse=Coalesce(Sum('remboursements__montant'), Value(Decimal('0.00'))),
    )


def reservation_verrouillee(reservation):
    """
    Relit la réservation sous verrou, dans la transaction en cours. La page de saisie de l'admin
    Django est une seule transaction : verrouiller dès la vérification du formulaire empêche
    deux saisies simultanées de dépasser ensemble le montant (P2).
    """
    return Reservation.objects.select_for_update().get(pk=reservation.pk)


def verifier_paiement(*, reservation, montant, date_paiement=None):
    """P1, P2 et P3, sans rien enregistrer (utilisé aussi par le formulaire de l'admin Django)."""
    if montant is None or montant <= MONTANT_MINIMUM:
        raise ErreurMetier(gettext("Le montant doit être strictement positif."), champ='montant')
    if date_paiement is not None and date_paiement > timezone.now():
        raise ErreurMetier(
            gettext("La date de paiement ne peut pas être dans le futur."), champ='date_paiement',
        )
    if reservation.statut == StatutReservation.ANNULEE:
        raise ErreurMetier(
            gettext("Cette réservation est annulée : elle ne peut plus recevoir de paiement."),
            champ='reservation',
        )
    _verifier_plafond(reservation, montant)


def _confirmer_si_en_attente(reservation):
    """P4 : un premier paiement confirme la réservation, ou le paiement est refusé."""
    if reservation.statut != StatutReservation.EN_ATTENTE:
        return
    try:
        service_reservations.confirmer_reservation(reservation)
    except ErreurMetier as erreur:
        raise ErreurMetier(
            gettext("Paiement refusé : {message}").format(message=erreur.message),
            champ='reservation',
        )


def enregistrer_paiement(*, reservation, montant, mode_paiement, date_paiement=None):
    """Enregistre un paiement reçu et confirme la réservation si elle était en attente."""
    service_moyens.verifier_moyen_utilisable(mode_paiement)
    with transaction.atomic():
        courante = reservation_verrouillee(reservation)
        verifier_paiement(reservation=courante, montant=montant, date_paiement=date_paiement)
        paiement = Paiement.objects.create(
            reservation=courante,
            montant=montant,
            mode_paiement=mode_paiement,
            date_paiement=date_paiement or timezone.now(),
        )
        _confirmer_si_en_attente(courante)
    reservation.statut = courante.statut
    return paiement
