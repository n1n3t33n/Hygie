"""
Accès du Chef d'équipe aux réservations à planifier (décision du 22/12/2026) : les
réservations « confirmées » d'une date qui n'ont pas encore de mission, triées par zone
du lieu de lavage figé sur la réservation (pour les regrouper en tournée), puis par créneau.
Le back-office (Réf. 58) propose les mêmes réservations, à partir d'une date.
"""
from apps.reservations.models import Reservation, StatutReservation


def reservations_a_planifier(date):
    """Réservations confirmées de la date sans mission, avec client, zone et véhicule."""
    return (
        Reservation.objects.filter(
            statut=StatutReservation.CONFIRMEE, date_reservation=date, mission__isnull=True,
        )
        .select_related('client__utilisateur', 'zone', 'type_vehicule', 'vehicule__type_vehicule')
        .order_by('zone__nom', 'creneau', 'id_reservation')
    )


def reservations_sans_mission(a_partir_du):
    """Réservations confirmées sans mission, à partir d'une date (choix du back-office)."""
    return (
        Reservation.objects.filter(
            statut=StatutReservation.CONFIRMEE, date_reservation__gte=a_partir_du,
            mission__isnull=True,
        )
        .select_related('client__utilisateur', 'zone', 'type_vehicule')
        .order_by('date_reservation', 'zone__nom', 'creneau', 'id_reservation')
    )
