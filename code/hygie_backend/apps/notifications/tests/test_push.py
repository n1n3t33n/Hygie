"""
Envoi push FCM : la bibliothèque firebase-admin est simulée (mock), aucun appel réseau.
Les réponses de FCM sont construites avec les vraies classes de firebase_admin.messaging.
"""
from unittest import mock

from django.db import transaction
from django.test import TestCase, override_settings
from firebase_admin import exceptions as erreurs_firebase
from firebase_admin import messaging

from apps.notifications.models import AppareilNotification, Notification, TypeNotification
from apps.notifications.services import push
from apps.notifications.services.notifications import notifier

from .fabriques import creer_appareil, creer_client, creer_notification

APPLICATION = object()
ENVOI = 'apps.notifications.services.push.messaging.send_each_for_multicast'


def _succes():
    return messaging.SendResponse({'name': 'projects/hygie/messages/1'}, None)


def _echec(erreur):
    return messaging.SendResponse(None, erreur)


class _PushTestCase(TestCase):

    def setUp(self):
        self.destinataire = creer_client()
        self.notification = creer_notification(self.destinataire)
        patch = mock.patch.object(push, 'application_firebase', return_value=APPLICATION)
        patch.start()
        self.addCleanup(patch.stop)


class EnvoiTests(_PushTestCase):

    def test_envoie_a_chaque_appareil_avec_les_donnees_en_texte(self):
        creer_appareil(self.destinataire, 'jeton-a')
        creer_appareil(self.destinataire, 'jeton-b', plateforme='ios')
        with mock.patch(ENVOI, return_value=messaging.BatchResponse([_succes(), _succes()])) as envoi:
            push.pousser_notifications([self.notification.pk])
        message = envoi.call_args.args[0]
        self.assertEqual(envoi.call_args.kwargs['app'], APPLICATION)
        self.assertEqual(message.tokens, ['jeton-a', 'jeton-b'])
        self.assertEqual(message.notification.title, 'Réservation confirmée')
        self.assertEqual(message.data, {
            'reservation_id': '1', 'type': 'reservation_confirmee',
            'notification_id': str(self.notification.pk),
        })

    def test_sans_appareil_aucun_envoi(self):
        with mock.patch(ENVOI) as envoi:
            push.pousser_notifications([self.notification.pk])
        envoi.assert_not_called()

    def test_jetons_non_enregistres_ou_d_un_autre_projet_supprimes(self):
        for jeton in ('valide', 'perime', 'autre-projet', 'refuse'):
            creer_appareil(self.destinataire, jeton)
        reponse = messaging.BatchResponse([
            _succes(),
            _echec(messaging.UnregisteredError('Jeton non enregistré')),
            _echec(messaging.SenderIdMismatchError('Autre projet')),
            _echec(erreurs_firebase.InvalidArgumentError('Requête invalide')),
        ])
        with mock.patch(ENVOI, return_value=reponse):
            with self.assertLogs('apps.notifications.services.push', 'INFO'):
                push.pousser_notifications([self.notification.pk])
        self.assertEqual(
            sorted(AppareilNotification.objects.values_list('jeton', flat=True)),
            ['refuse', 'valide'],
        )

    def test_panne_de_fcm_journalisee_sans_exception(self):
        creer_appareil(self.destinataire, 'jeton-a')
        autre = creer_notification(self.destinataire)
        panne = erreurs_firebase.UnavailableError('Service indisponible')
        with mock.patch(ENVOI, side_effect=[panne, messaging.BatchResponse([_succes()])]) as envoi:
            with self.assertLogs('apps.notifications.services.push', 'ERROR'):
                push.pousser_notifications([self.notification.pk, autre.pk])
        # La seconde notification est envoyée malgré l'échec de la première.
        self.assertEqual(envoi.call_count, 2)
        self.assertEqual(Notification.objects.count(), 2)
        self.assertTrue(AppareilNotification.objects.filter(jeton='jeton-a').exists())

    def test_echec_du_push_n_empeche_pas_l_action(self):
        creer_appareil(self.destinataire, 'jeton-a')
        with mock.patch(ENVOI, side_effect=RuntimeError('erreur inattendue')):
            with self.assertLogs('apps.notifications.services.push', 'ERROR'):
                with self.captureOnCommitCallbacks(execute=True), transaction.atomic():
                    creees = notifier(
                        [self.destinataire], TypeNotification.MISSION_TERMINEE, 'Lavage terminé', 'Merci !',
                    )
        self.assertTrue(Notification.objects.filter(pk=creees[0].pk).exists())


class ActivationTests(TestCase):
    """P2 et P3 : désactivation sans identifiants et initialisation paresseuse unique."""

    def setUp(self):
        push.reinitialiser()
        self.addCleanup(push.reinitialiser)

    @override_settings(FCM_FICHIER_IDENTIFIANTS='')
    def test_sans_identifiants_le_push_est_desactive(self):
        destinataire = creer_client()
        creer_appareil(destinataire)
        notification = creer_notification(destinataire)
        with mock.patch(ENVOI) as envoi:
            push.pousser_notifications([notification.pk])
        envoi.assert_not_called()
        self.assertIsNone(push.application_firebase())

    @override_settings(FCM_FICHIER_IDENTIFIANTS='identifiants.json')
    def test_initialisation_une_seule_fois(self):
        with mock.patch.object(push, 'credentials'), mock.patch.object(push, 'firebase_admin') as sdk:
            premiere = push.application_firebase()
            seconde = push.application_firebase()
            push.reinitialiser()
        sdk.initialize_app.assert_called_once()
        self.assertIs(premiere, seconde)
        self.assertEqual(sdk.initialize_app.call_args.kwargs['name'], push.NOM_APPLICATION_FIREBASE)

    @override_settings(FCM_FICHIER_IDENTIFIANTS='introuvable.json')
    def test_identifiants_invalides_desactivent_le_push(self):
        with mock.patch.object(push.credentials, 'Certificate', side_effect=OSError('introuvable')):
            with self.assertLogs('apps.notifications.services.push', 'ERROR'):
                self.assertIsNone(push.application_firebase())
            # Une seule tentative : pas de nouvelle erreur à chaque notification.
            self.assertIsNone(push.application_firebase())
