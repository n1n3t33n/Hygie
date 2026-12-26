"""Rappel la veille du lavage (règles RP1 à RP3 de services/rappels.py)."""
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from apps.notifications.models import Notification, TypeNotification
from apps.reservations.models import Creneau, Reservation, StatutReservation
from apps.reservations.services import rappels as service

from .fabriques import creer_client, creer_reservation, dans

POUSSER = 'apps.notifications.services.push.pousser_notifications'


def rappels():
    return Notification.objects.filter(type=TypeNotification.RAPPEL_VEILLE)


class RappelVeilleTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()

    def test_rappel_pour_une_reservation_confirmee_de_demain(self):
        reservation = creer_reservation(
            self.client_hygie, date=dans(1), creneau=Creneau.SOIR,
            statut=StatutReservation.CONFIRMEE,
        )
        with mock.patch(POUSSER) as pousser, self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(service.envoyer_rappels_veille(), 1)
        [notification] = rappels()
        self.assertEqual(notification.destinataire_id, self.client_hygie.pk)
        self.assertEqual(notification.donnees, {'reservation_id': reservation.pk})
        self.assertIn('Soir', notification.message)
        pousser.assert_called_once_with([notification.pk])
        reservation.refresh_from_db()
        self.assertIsNotNone(reservation.rappel_envoye_le)

    def test_un_seul_rappel_meme_si_la_commande_repasse(self):
        creer_reservation(self.client_hygie, date=dans(1), statut=StatutReservation.CONFIRMEE)
        self.assertEqual(service.envoyer_rappels_veille(), 1)
        self.assertEqual(service.envoyer_rappels_veille(), 0)
        self.assertEqual(rappels().count(), 1)

    def test_pas_de_rappel_hors_reservation_confirmee_de_demain(self):
        for statut in (StatutReservation.EN_ATTENTE, StatutReservation.TERMINEE):
            creer_reservation(
                self.client_hygie, date=dans(1), statut=statut,
                creneau=Creneau.MATIN if statut == StatutReservation.EN_ATTENTE else Creneau.SOIR,
            )
        creer_reservation(
            self.client_hygie, date=dans(1), creneau=Creneau.MATIN,
            statut=StatutReservation.ANNULEE, motif_annulation='client',
        )
        creer_reservation(self.client_hygie, date=dans(2), statut=StatutReservation.CONFIRMEE)
        creer_reservation(self.client_hygie, date=dans(0), statut=StatutReservation.CONFIRMEE)
        self.assertEqual(service.envoyer_rappels_veille(), 0)
        self.assertFalse(rappels().exists())

    def test_confirmee_apres_un_passage_rappelee_au_suivant(self):
        reservation = creer_reservation(self.client_hygie, date=dans(1))
        self.assertEqual(service.envoyer_rappels_veille(), 0)
        Reservation.objects.filter(pk=reservation.pk).update(statut=StatutReservation.CONFIRMEE)
        self.assertEqual(service.envoyer_rappels_veille(), 1)

    def test_un_echec_d_enregistrement_annule_le_marquage(self):
        reservation = creer_reservation(
            self.client_hygie, date=dans(1), statut=StatutReservation.CONFIRMEE,
        )
        with mock.patch.object(service.notifications, 'rappels_veille', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                service.envoyer_rappels_veille()
        reservation.refresh_from_db()
        self.assertIsNone(reservation.rappel_envoye_le)  # repartira au passage suivant


class CommandeRappelsTests(TestCase):

    def test_simulation_puis_envoi(self):
        creer_reservation(creer_client(), date=dans(1), statut=StatutReservation.CONFIRMEE)
        sortie = StringIO()
        call_command('envoyer_rappels_veille', '--dry-run', stdout=sortie)
        self.assertIn('1 rappel(s) partiraient', sortie.getvalue())
        self.assertFalse(rappels().exists())
        sortie = StringIO()
        call_command('envoyer_rappels_veille', stdout=sortie)
        self.assertIn('1 rappel(s) de la veille envoyé(s)', sortie.getvalue())
        self.assertEqual(rappels().count(), 1)
