"""Notifications envoyées au Client par les réservations (décision du 24/12/2026)."""
from unittest import mock

from django.test import TestCase

from apps.notifications.models import Notification, TypeNotification
from apps.reservations.models import MotifAnnulation, StatutReservation
from apps.reservations.services import reservations as service
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import creer_client, creer_reservation, dans

POUSSER = 'apps.notifications.services.push.pousser_notifications'


def notifications_de(client):
    return list(Notification.objects.filter(destinataire=client.utilisateur))


class ConfirmationTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(self.client_hygie, date=dans(2))

    def test_le_client_est_prevenu_et_le_push_suit_la_validation(self):
        with mock.patch(POUSSER) as pousser, self.captureOnCommitCallbacks(execute=True):
            service.confirmer_reservation(self.reservation)
        [notification] = notifications_de(self.client_hygie)
        self.assertEqual(notification.type, TypeNotification.RESERVATION_CONFIRMEE)
        self.assertEqual(notification.donnees, {'reservation_id': self.reservation.pk})
        self.assertIn(dans(2).strftime('%d/%m/%Y'), notification.message)
        pousser.assert_called_once_with([notification.pk])

    def test_confirmation_refusee_aucune_notification(self):
        service.confirmer_reservation(self.reservation)
        with self.assertRaises(ErreurMetier):
            service.confirmer_reservation(self.reservation)
        self.assertEqual(len(notifications_de(self.client_hygie)), 1)


class AnnulationTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(self.client_hygie, date=dans(3))

    def test_annulation_par_un_administrateur_prevenue(self):
        service.annuler_reservation(self.reservation, acteur_est_admin=True)
        [notification] = notifications_de(self.client_hygie)
        self.assertEqual(notification.type, TypeNotification.RESERVATION_ANNULEE)
        self.assertEqual(notification.donnees, {'reservation_id': self.reservation.pk})

    def test_annulation_par_le_client_non_notifiee(self):
        service.annuler_reservation(self.reservation)
        self.assertEqual(notifications_de(self.client_hygie), [])


class ExpirationTests(TestCase):

    def test_chaque_reservation_expiree_prevenue_et_les_confirmees_ignorees(self):
        client_hygie = creer_client()
        echue_1 = creer_reservation(client_hygie, date=dans(-1))
        echue_2 = creer_reservation(client_hygie, date=dans(-2))
        creer_reservation(creer_client(), date=dans(-1), statut=StatutReservation.CONFIRMEE)
        self.assertEqual(service.expirer_reservations_echues(), 2)
        notifications = notifications_de(client_hygie)
        self.assertEqual({n.type for n in notifications}, {TypeNotification.RESERVATION_EXPIREE})
        self.assertEqual(
            sorted(n.donnees['reservation_id'] for n in notifications), sorted([echue_1.pk, echue_2.pk]),
        )
        echue_1.refresh_from_db()
        self.assertEqual(echue_1.motif_annulation, MotifAnnulation.EXPIRATION)
        self.assertEqual(Notification.objects.count(), 2)

    def test_rien_a_expirer(self):
        self.assertEqual(service.expirer_reservations_echues(), 0)
        self.assertFalse(Notification.objects.exists())
