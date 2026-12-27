from unittest import mock

from django.db import DatabaseError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.notifications.models import Notification, TypeNotification
from apps.notifications.services import notifications as service

from .fabriques import creer_agent, creer_client, creer_notification

TYPE = TypeNotification.MISSION_DEMARREE


class _ErreurAction(Exception):
    """Erreur simulée de l'action métier qui notifie."""


class NotifierTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.agent = creer_agent()

    def test_cree_une_notification_par_destinataire_sans_doublon(self):
        with mock.patch.object(service.push, 'pousser_notifications'):
            creees = service.notifier(
                [self.client_hygie, self.agent.pk, self.client_hygie, None],
                TYPE, 'Lavage démarré', 'Nos agents ont commencé.', {'mission_id': 7},
            )
        self.assertEqual(len(creees), 2)
        self.assertEqual(
            sorted(Notification.objects.values_list('destinataire_id', flat=True)),
            sorted([self.client_hygie.pk, self.agent.pk]),
        )
        notification = Notification.objects.get(destinataire=self.agent)
        self.assertEqual(notification.donnees, {'mission_id': 7})
        self.assertIsNone(notification.lue_le)

    def test_le_push_part_seulement_apres_la_validation(self):
        with mock.patch.object(service.push, 'pousser_notifications') as pousser:
            with self.captureOnCommitCallbacks(execute=False) as rappels:
                creees = service.notifier([self.client_hygie], TYPE, 'Titre', 'Message')
                pousser.assert_not_called()
            self.assertEqual(len(rappels), 1)
            rappels[0]()
        pousser.assert_called_once_with([creees[0].pk])

    def test_action_annulee_aucune_notification_ni_push(self):
        with mock.patch.object(service.push, 'pousser_notifications') as pousser:
            with self.captureOnCommitCallbacks(execute=True) as rappels:
                with self.assertRaises(_ErreurAction), transaction.atomic():
                    service.notifier([self.client_hygie], TYPE, 'Titre', 'Message')
                    raise _ErreurAction()
        self.assertEqual(rappels, [])
        pousser.assert_not_called()
        self.assertFalse(Notification.objects.exists())

    def test_echec_d_ecriture_ne_casse_pas_l_action(self):
        with mock.patch.object(Notification.objects, 'bulk_create', side_effect=DatabaseError('panne')):
            with self.assertLogs('apps.notifications.services.notifications', 'ERROR'):
                with transaction.atomic():
                    self.assertEqual(service.notifier([self.client_hygie], TYPE, 'Titre', 'Message'), [])
                    # La transaction de l'action reste utilisable.
                    creer_notification(self.agent)
        self.assertEqual(Notification.objects.count(), 1)

    def test_sans_destinataire_rien_n_est_cree(self):
        with self.captureOnCommitCallbacks(execute=True) as rappels:
            self.assertEqual(service.notifier([], TYPE, 'Titre', 'Message'), [])
        self.assertEqual(rappels, [])

    def test_type_inconnu_ou_titre_trop_long_refuses(self):
        with self.assertRaises(ValueError):
            service.notifier([self.client_hygie], 'inconnu', 'Titre', 'Message')
        with self.assertRaises(ValueError):
            service.notifier([self.client_hygie], TYPE, 'x' * 121, 'Message')


class LectureTests(TestCase):

    def setUp(self):
        self.moi = creer_client()
        self.autre = creer_client()

    def test_lister_les_siennes_et_filtrer_les_non_lues(self):
        lue = creer_notification(self.moi, lue_le=timezone.now())
        non_lue = creer_notification(self.moi)
        creer_notification(self.autre)
        self.assertEqual(list(service.notifications_de(self.moi)), [non_lue, lue])
        self.assertEqual(list(service.notifications_de(self.moi, non_lues=True)), [non_lue])
        self.assertEqual(service.nombre_non_lues(self.moi), 1)

    def test_marquer_comme_lue_garde_la_premiere_date(self):
        notification = service.marquer_comme_lue(creer_notification(self.moi))
        premiere = notification.lue_le
        self.assertIsNotNone(premiere)
        self.assertEqual(service.marquer_comme_lue(notification).lue_le, premiere)

    def test_tout_marquer_ne_touche_que_les_siennes(self):
        creer_notification(self.moi)
        creer_notification(self.moi)
        creer_notification(self.moi, lue_le=timezone.now())
        creer_notification(self.autre)
        self.assertEqual(service.tout_marquer_comme_lu(self.moi), 2)
        self.assertEqual(service.nombre_non_lues(self.moi), 0)
        self.assertEqual(service.nombre_non_lues(self.autre), 1)
