"""Accès du Chef aux réservations à planifier (Réf. 40) : requête du service."""
from django.test import TestCase

from apps.missions.services import planification as service
from apps.reservations.models import Creneau, StatutReservation

from .fabriques import (
    creer_agent, creer_chef, creer_client, creer_mission, creer_reservation, creer_tournee,
    creer_vehicule, creer_zone, dans, reservation_confirmee,
)


class ReservationsAPlanifierTests(TestCase):

    def test_seules_les_reservations_confirmees_de_la_date_sans_mission_sont_retournees(self):
        voulue = reservation_confirmee(dans(2))
        creer_reservation(creer_client(), date=dans(2), statut=StatutReservation.EN_ATTENTE)
        creer_reservation(creer_client(), date=dans(2), statut=StatutReservation.ANNULEE)
        creer_reservation(creer_client(), date=dans(2), statut=StatutReservation.TERMINEE)
        reservation_confirmee(dans(3))
        planifiee = reservation_confirmee(dans(2))
        creer_mission(creer_tournee(creer_chef(), dans(2)), [creer_agent()], planifiee)
        self.assertEqual(list(service.reservations_a_planifier(dans(2))), [voulue])

    def test_tri_par_zone_puis_creneau(self):
        zone_a, zone_b = creer_zone('Angré'), creer_zone('Zone 4')
        b_matin = reservation_confirmee(dans(2), Creneau.MATIN, creer_client(zone=zone_b))
        a_soir = reservation_confirmee(dans(2), Creneau.SOIR, creer_client(zone=zone_a))
        a_matin = reservation_confirmee(dans(2), Creneau.MATIN, creer_client(zone=zone_a))
        self.assertEqual(
            list(service.reservations_a_planifier(dans(2))), [a_matin, a_soir, b_matin],
        )

    def test_aucun_n_plus_un_sur_client_lieu_et_vehicule(self):
        for _ in range(4):
            client = creer_client()
            reservation_confirmee(dans(2), client=client, vehicule=creer_vehicule(client))
        with self.assertNumQueries(1):
            for reservation in service.reservations_a_planifier(dans(2)):
                str(reservation.client)
                reservation.zone.nom  # lieu figé sur la réservation
                reservation.vehicule.immatriculation
