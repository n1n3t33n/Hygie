"""
Règles de gestion de l'entité Paiement (séquence P4, RG10). Saisie manuelle par un
administrateur habilité tant que l'intégration mobile money n'existe pas.

Décisions appliquées (22/12/2026, provisoires) :
  P1 — montant strictement positif ; mode parmi Wave, Orange Money, MTN Money (RG10, imposé
       par le modèle) ; date de paiement par défaut « maintenant », jamais dans le futur ;
  P2 — plusieurs paiements par réservation (acompte puis solde), sans plafond : le montant
       facturé n'est pas relié au catalogue des tarifs (décision du 07/09/2026) ;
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

from apps.paiements.models import Paiement
from apps.reservations.models import Reservation, StatutReservation
from apps.reservations.services import reservations as service_reservations
from apps.reservations.services.exceptions import ErreurMetier

MONTANT_MINIMUM = Decimal('0')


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


def verifier_paiement(*, reservation, montant, date_paiement=None):
    """P1 et P3, sans rien enregistrer (utilisé aussi par le formulaire de l'admin Django)."""
    if montant is None or montant <= MONTANT_MINIMUM:
        raise ErreurMetier("Le montant doit être strictement positif.", champ='montant')
    if date_paiement is not None and date_paiement > timezone.now():
        raise ErreurMetier(
            "La date de paiement ne peut pas être dans le futur.", champ='date_paiement',
        )
    if reservation.statut == StatutReservation.ANNULEE:
        raise ErreurMetier(
            "Cette réservation est annulée : elle ne peut plus recevoir de paiement.",
            champ='reservation',
        )


def _confirmer_si_en_attente(reservation):
    """P4 : un premier paiement confirme la réservation, ou le paiement est refusé."""
    if reservation.statut != StatutReservation.EN_ATTENTE:
        return
    try:
        service_reservations.confirmer_reservation(reservation)
    except ErreurMetier as erreur:
        raise ErreurMetier(f"Paiement refusé : {erreur.message}", champ='reservation')


def enregistrer_paiement(*, reservation, montant, mode_paiement, date_paiement=None):
    """Enregistre un paiement reçu et confirme la réservation si elle était en attente."""
    with transaction.atomic():
        courante = Reservation.objects.select_for_update().get(pk=reservation.pk)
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
