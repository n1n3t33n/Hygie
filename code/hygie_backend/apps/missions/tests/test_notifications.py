"""Notifications envoyées par les missions (décision du 24/12/2026)."""
from django.test import TestCase

from apps.missions.services import execution as service_execution
from apps.missions.services import missions as service_missions
from apps.notifications.models import Notification, TypeNotification

from .fabriques import (
    StockageTemporaireMixin, aujourd_hui, creer_agent, creer_chef, creer_mission, creer_png,
    creer_tournee, dans, reservation_confirmee,
)


def types_par_destinataire():
    return {
        (destinataire, type_notification)
        for destinataire, type_notification in Notification.objects.values_list('destinataire_id', 'type')
    }


class PlanificationTests(TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.tournee = creer_tournee(self.chef, dans(2))
        self.reservation = reservation_confirmee(dans(2))
        self.agent_1, self.agent_2, self.agent_3 = creer_agent(), creer_agent(), creer_agent()

    def _creer(self, agents):
        return service_missions.creer_mission(
            chef=self.chef, tournee=self.tournee, reservation=self.reservation, agents=agents,
        )

    def test_creation_previent_le_client_et_les_agents_affectes(self):
        mission = self._creer([self.agent_1, self.agent_2])
        self.assertEqual(types_par_destinataire(), {
            (self.reservation.client_id, TypeNotification.MISSION_PLANIFIEE),
            (self.agent_1.pk, TypeNotification.MISSION_AFFECTEE),
            (self.agent_2.pk, TypeNotification.MISSION_AFFECTEE),
        })
        notification = Notification.objects.get(destinataire_id=self.reservation.client_id)
        self.assertEqual(notification.donnees, {'mission_id': mission.pk, 'reservation_id': self.reservation.pk})
        self.assertIn('2 agents affectés', notification.message)

    def test_modification_previent_le_client_et_les_seuls_nouveaux_agents(self):
        mission = self._creer([self.agent_1, self.agent_2])
        Notification.objects.all().delete()
        service_missions.modifier_agents(mission, chef=self.chef, agents=[self.agent_2, self.agent_3])
        self.assertEqual(types_par_destinataire(), {
            (self.reservation.client_id, TypeNotification.MISSION_AGENTS_MODIFIES),
            (self.agent_3.pk, TypeNotification.MISSION_AFFECTEE),
        })

    def test_equipe_inchangee_aucune_notification(self):
        mission = self._creer([self.agent_1])
        Notification.objects.all().delete()
        service_missions.modifier_agents(mission, chef=self.chef, agents=[self.agent_1])
        self.assertFalse(Notification.objects.exists())


class ExecutionTests(StockageTemporaireMixin, TestCase):

    def setUp(self):
        self.agent = creer_agent()
        self.reservation = reservation_confirmee(aujourd_hui())
        self.mission = creer_mission(creer_tournee(creer_chef(), aujourd_hui()), [self.agent], self.reservation)

    def _notification_du_client(self, type_notification):
        return Notification.objects.get(destinataire_id=self.reservation.client_id, type=type_notification)

    def test_demarrage_et_fin_previennent_le_client(self):
        utilisateur = self.agent.utilisateur
        service_execution.demarrer_mission(self.mission, utilisateur=utilisateur, photo_avant=creer_png())
        demarree = self._notification_du_client(TypeNotification.MISSION_DEMARREE)
        self.assertEqual(demarree.donnees, {'mission_id': self.mission.pk, 'reservation_id': self.reservation.pk})
        service_execution.terminer_mission(self.mission, utilisateur=utilisateur, photo_apres=creer_png())
        terminee = self._notification_du_client(TypeNotification.MISSION_TERMINEE)
        self.assertIn('avis', terminee.message)
        # Seul le Client est prévenu de l'exécution.
        self.assertEqual(Notification.objects.exclude(destinataire_id=self.reservation.client_id).count(), 0)
