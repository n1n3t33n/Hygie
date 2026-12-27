"""Règles RG1, R1, RG5, A3, RG6 et RG4, transitions d'état et expiration (services/reservations.py)."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.reservations.models import Creneau, MotifAnnulation, Reservation, StatutReservation
from apps.reservations.services import reservations as service
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    aujourd_hui, creer_abonnement, creer_administrateur, creer_agent, creer_client,
    creer_reservation, creer_type_vehicule, creer_vehicule, dans, GROUPE_RESERVATIONS,
)


class CreationReservationTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.type_vehicule = creer_type_vehicule()

    def _reserver(self, **valeurs):
        donnees = {
            'client': self.client_hygie, 'date_reservation': dans(1), 'creneau': Creneau.MATIN,
            'type_vehicule': self.type_vehicule,
        }
        donnees.update(valeurs)
        return service.creer_reservation(**donnees)

    def test_reservation_creee_en_attente_pour_demain(self):
        reservation = self._reserver()
        self.assertEqual(reservation.statut, StatutReservation.EN_ATTENTE)
        self.assertIsNone(reservation.motif_annulation)

    def test_rg1_refusee_sans_point_d_eau(self):
        sans_eau = creer_client(point_eau=False)
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(client=sans_eau)
        self.assertIsNone(contexte.exception.champ)

    def test_r1_refusee_pour_aujourd_hui(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(date_reservation=aujourd_hui())
        self.assertEqual(contexte.exception.champ, 'date_reservation')

    def test_r1_aucun_horizon_maximum(self):
        self.assertIsNotNone(self._reserver(date_reservation=dans(365)).pk)

    def test_rg5_reservation_possible_sans_vehicule(self):
        self.assertIsNone(self._reserver(vehicule=None).vehicule)

    def test_rg5_vehicule_d_un_autre_client_refuse(self):
        vehicule_etranger = creer_vehicule(creer_client())
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(vehicule=vehicule_etranger)
        self.assertEqual(contexte.exception.champ, 'vehicule')


class UniciteCreneauParClientTests(TestCase):
    """RG6 (décision du 22/12/2026 : règle par client) : une réservation active par date et créneau."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.type_vehicule = creer_type_vehicule()
        self.reservation = service.creer_reservation(
            client=self.client_hygie, date_reservation=dans(3), creneau=Creneau.SOIR,
            type_vehicule=self.type_vehicule,
        )

    def test_meme_client_meme_date_meme_creneau_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.creer_reservation(
                client=self.client_hygie, date_reservation=dans(3), creneau=Creneau.SOIR,
                type_vehicule=self.type_vehicule,
            )
        self.assertEqual(contexte.exception.champ, 'creneau')

    def test_meme_client_autre_creneau_accepte(self):
        autre = service.creer_reservation(
            client=self.client_hygie, date_reservation=dans(3), creneau=Creneau.MATIN,
            type_vehicule=self.type_vehicule,
        )
        self.assertIsNotNone(autre.pk)

    def test_deux_clients_differents_peuvent_reserver_le_meme_creneau(self):
        autre = service.creer_reservation(
            client=creer_client(), date_reservation=dans(3), creneau=Creneau.SOIR,
            type_vehicule=self.type_vehicule,
        )
        self.assertIsNotNone(autre.pk)

    def test_le_creneau_se_libere_apres_annulation(self):
        service.annuler_reservation(self.reservation)
        nouvelle = service.creer_reservation(
            client=self.client_hygie, date_reservation=dans(3), creneau=Creneau.SOIR,
            type_vehicule=self.type_vehicule,
        )
        self.assertEqual(nouvelle.statut, StatutReservation.EN_ATTENTE)


class ReservationSurAbonnementTests(TestCase):
    """A3 : même client, date comprise dans la période de l'abonnement (bornes incluses)."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(self.client_hygie, debut=aujourd_hui(), fin=dans(10))

    def _reserver(self, date, abonnement=None):
        return service.creer_reservation(
            client=self.client_hygie, date_reservation=date, creneau=Creneau.MATIN,
            abonnement=abonnement or self.abonnement,
            type_vehicule=(abonnement or self.abonnement).type_vehicule,
        )

    def test_date_egale_a_la_fin_acceptee(self):
        self.assertEqual(self._reserver(dans(10)).abonnement, self.abonnement)

    def test_date_apres_la_fin_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(dans(11))
        self.assertEqual(contexte.exception.champ, 'abonnement')

    def test_abonnement_sans_fin_accepte_une_date_lointaine(self):
        sans_fin = creer_abonnement(self.client_hygie, debut=dans(20), fin=None)
        self.assertIsNotNone(self._reserver(dans(400), abonnement=sans_fin).pk)

    def test_abonnement_d_un_autre_client_refuse(self):
        etranger = creer_abonnement(creer_client(), debut=aujourd_hui())
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(dans(2), abonnement=etranger)
        self.assertEqual(contexte.exception.champ, 'abonnement')


class AnnulationReservationTests(TestCase):
    """RG4 : le Client jusqu'à la veille incluse ; l'Administrateur jusqu'à « terminée »."""

    def setUp(self):
        self.client_hygie = creer_client()

    def test_client_annule_la_veille_avec_motif_client(self):
        reservation = creer_reservation(self.client_hygie, date=dans(1))
        service.annuler_reservation(reservation)
        reservation.refresh_from_db()
        self.assertEqual(reservation.statut, StatutReservation.ANNULEE)
        self.assertEqual(reservation.motif_annulation, MotifAnnulation.CLIENT)

    def test_client_ne_peut_pas_annuler_le_jour_meme(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        with self.assertRaises(ErreurMetier):
            service.annuler_reservation(reservation)
        reservation.refresh_from_db()
        self.assertEqual(reservation.statut, StatutReservation.EN_ATTENTE)

    def test_administrateur_annule_le_jour_meme_avec_motif_administrateur(self):
        reservation = creer_reservation(
            self.client_hygie, date=aujourd_hui(), statut=StatutReservation.CONFIRMEE,
        )
        service.annuler_reservation(reservation, acteur_est_admin=True)
        reservation.refresh_from_db()
        self.assertEqual(reservation.motif_annulation, MotifAnnulation.ADMINISTRATEUR)

    def test_reservation_deja_annulee_refusee(self):
        reservation = creer_reservation(self.client_hygie, statut=StatutReservation.ANNULEE)
        with self.assertRaises(ErreurMetier):
            service.annuler_reservation(reservation, acteur_est_admin=True)

    def test_reservation_terminee_ne_peut_plus_etre_annulee_meme_par_un_administrateur(self):
        reservation = creer_reservation(
            self.client_hygie, date=dans(-1), statut=StatutReservation.TERMINEE,
        )
        with self.assertRaises(ErreurMetier):
            service.annuler_reservation(reservation, acteur_est_admin=True)


class TransitionsEtatTests(TestCase):
    """en attente -> confirmée (au plus tard le jour J) -> terminée (au plus tôt le jour J)."""

    def setUp(self):
        self.client_hygie = creer_client()

    def test_confirmer_une_reservation_en_attente(self):
        reservation = creer_reservation(self.client_hygie, date=dans(2))
        service.confirmer_reservation(reservation)
        reservation.refresh_from_db()
        self.assertEqual(reservation.statut, StatutReservation.CONFIRMEE)

    def test_confirmer_le_jour_meme_accepte(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        service.confirmer_reservation(reservation)
        self.assertEqual(reservation.statut, StatutReservation.CONFIRMEE)

    def test_confirmer_une_reservation_dont_la_date_est_passee_refuse(self):
        reservation = creer_reservation(self.client_hygie, date=dans(-1))
        with self.assertRaises(ErreurMetier):
            service.confirmer_reservation(reservation)

    def test_confirmer_une_reservation_deja_confirmee_refuse(self):
        reservation = creer_reservation(self.client_hygie, statut=StatutReservation.CONFIRMEE)
        with self.assertRaises(ErreurMetier):
            service.confirmer_reservation(reservation)

    def test_terminer_le_jour_prevu_accepte(self):
        reservation = creer_reservation(
            self.client_hygie, date=aujourd_hui(), statut=StatutReservation.CONFIRMEE,
        )
        service.terminer_reservation(reservation)
        reservation.refresh_from_db()
        self.assertEqual(reservation.statut, StatutReservation.TERMINEE)

    def test_terminer_avant_le_jour_prevu_refuse(self):
        reservation = creer_reservation(
            self.client_hygie, date=dans(1), statut=StatutReservation.CONFIRMEE,
        )
        with self.assertRaises(ErreurMetier):
            service.terminer_reservation(reservation)

    def test_terminer_une_reservation_non_confirmee_refuse(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        with self.assertRaises(ErreurMetier):
            service.terminer_reservation(reservation)


class ExpirationTests(TestCase):
    """Une réservation encore « en attente » le lendemain de sa date est annulée (motif expiration)."""

    def setUp(self):
        client_hygie = creer_client()
        self.echue = creer_reservation(client_hygie, date=dans(-1))
        self.du_jour = creer_reservation(client_hygie, date=aujourd_hui())
        self.confirmee_passee = creer_reservation(
            client_hygie, date=dans(-2), statut=StatutReservation.CONFIRMEE,
        )

    def test_seule_la_reservation_en_attente_passee_est_annulee(self):
        self.assertEqual(service.expirer_reservations_echues(), 1)
        self.echue.refresh_from_db()
        self.assertEqual(self.echue.statut, StatutReservation.ANNULEE)
        self.assertEqual(self.echue.motif_annulation, MotifAnnulation.EXPIRATION)
        self.du_jour.refresh_from_db()
        self.confirmee_passee.refresh_from_db()
        self.assertEqual(self.du_jour.statut, StatutReservation.EN_ATTENTE)
        self.assertEqual(self.confirmee_passee.statut, StatutReservation.CONFIRMEE)

    def test_relancer_l_expiration_ne_trouve_plus_rien(self):
        service.expirer_reservations_echues()
        self.assertEqual(service.expirer_reservations_echues(), 0)

    def test_commande_en_simulation_ne_modifie_rien(self):
        sortie = StringIO()
        call_command('expirer_reservations', '--dry-run', stdout=sortie)
        self.assertIn('1 réservation(s)', sortie.getvalue())
        self.echue.refresh_from_db()
        self.assertEqual(self.echue.statut, StatutReservation.EN_ATTENTE)

    def test_commande_annule_les_reservations_echues(self):
        sortie = StringIO()
        call_command('expirer_reservations', stdout=sortie)
        self.assertIn('1 réservation(s)', sortie.getvalue())
        self.assertEqual(
            Reservation.objects.filter(motif_annulation=MotifAnnulation.EXPIRATION).count(), 1,
        )


class ReservationsAccessiblesTests(TestCase):

    def test_chacun_ne_voit_que_ce_que_son_role_autorise(self):
        client_a, client_b = creer_client(), creer_client()
        reservation_a = creer_reservation(client_a)
        creer_reservation(client_b)
        admin = creer_administrateur(GROUPE_RESERVATIONS)
        self.assertQuerySetEqual(service.reservations_accessibles(client_a.utilisateur), [reservation_a])
        self.assertEqual(service.reservations_accessibles(admin.utilisateur).count(), 2)
        self.assertFalse(service.reservations_accessibles(creer_agent().utilisateur).exists())
