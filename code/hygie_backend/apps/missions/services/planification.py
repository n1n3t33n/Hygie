"""
Accès du Chef d'équipe aux réservations à planifier (décision du 22/12/2026) : les
réservations « confirmées » d'une date qui n'ont pas encore de mission, triées par zone
du client (pour les regrouper en tournée), puis par créneau.
"""
from apps.reservations.models import Reservation, StatutReservation


def reservations_a_planifier(date):
    """Réservations confirmées de la date sans mission, avec client, zone et véhicule."""
    return (
        Reservation.objects.filter(
            statut=StatutReservation.CONFIRMEE, date_reservation=date, mission__isnull=True,
        )
        .select_related('client__utilisateur', 'client__zone', 'vehicule')
        .order_by('client__zone__nom', 'creneau', 'id_reservation')
    )
