"""Notification des Administrateurs à chaque signalement (décision du 24/12/2026)."""
from django.test import TestCase

from apps.evaluations.services import signalements as service_signalements
from apps.evaluations.tests.fabriques import GROUPE_EVALUATIONS, creer_mission
from apps.notifications.models import Notification, TypeNotification
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import creer_administrateur, creer_client, creer_superuser


class SignalementNotifieTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.mission = creer_mission(self.client_hygie, etat='en_cours')
        self.habilite = creer_administrateur(GROUPE_EVALUATIONS).utilisateur
        self.superuser = creer_superuser()
        self.sans_permission = creer_administrateur().utilisateur
        self.inactif = creer_administrateur(GROUPE_EVALUATIONS).utilisateur
        self.inactif.is_active = False
        self.inactif.save(update_fields=['is_active'])

    def test_les_administrateurs_actifs_habilites_sont_prevenus(self):
        signalement = service_signalements.creer_signalement(
            self.client_hygie.utilisateur, self.mission, 'Rayure sur la portière',
        )
        notifications = Notification.objects.filter(type=TypeNotification.SIGNALEMENT_CREE)
        self.assertEqual(
            set(notifications.values_list('destinataire_id', flat=True)),
            {self.habilite.pk, self.superuser.pk},
        )
        notification = notifications.first()
        self.assertEqual(notification.donnees, {'signalement_id': signalement.pk, 'mission_id': self.mission.pk})
        # La description (texte libre du client) n'est jamais recopiée.
        self.assertNotIn('Rayure', notification.message)

    def test_signalement_refuse_aucune_notification(self):
        planifiee = creer_mission(self.client_hygie, etat='planifiee')
        with self.assertRaises(ErreurMetier):
            service_signalements.creer_signalement(self.client_hygie.utilisateur, planifiee, 'Trop tôt')
        self.assertFalse(Notification.objects.exists())
