"""Missions (Réf. 38) : règles M2 à M4, RG8, conflit d'agent et visibilité."""
from django.test import TestCase

from apps.missions.models import Mission, Realise
from apps.missions.services import missions as service
from apps.missions.services.exceptions import ActionNonAutorisee
from apps.reservations.models import Creneau, StatutReservation
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    GROUPE_MISSIONS, creer_administrateur, creer_agent, creer_chef, creer_client,
    creer_mission, creer_reservation, creer_tournee, dans, reservation_confirmee,
)


def _creer(chef, tournee, reservation, agents):
    return service.creer_mission(
        chef=chef, tournee=tournee, reservation=reservation, agents=agents,
    )


class CreationMissionTests(TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.tournee = creer_tournee(self.chef, dans(2))
        self.reservation = reservation_confirmee(dans(2))
        self.agent = creer_agent()

    def test_m2_le_chef_cree_la_mission_avec_ses_agents(self):
        mission = _creer(self.chef, self.tournee, self.reservation, [self.agent, self.chef])
        self.assertEqual(mission.tournee, self.tournee)
        self.assertEqual(mission.statut, 'planifiee')
        self.assertEqual(set(mission.agents.all()), {self.agent, self.chef})

    def test_m3_les_doublons_dans_la_liste_d_agents_sont_ignores(self):
        mission = _creer(self.chef, self.tournee, self.reservation, [self.agent, self.agent])
        self.assertEqual(mission.agents.count(), 1)

    def test_rg8_un_autre_chef_ne_cree_pas_de_mission_dans_cette_tournee(self):
        with self.assertRaises(ActionNonAutorisee):
            _creer(creer_chef(), self.tournee, self.reservation, [self.agent])
        self.assertFalse(Mission.objects.exists())

    def test_rg8_un_agent_laveur_ne_cree_pas_de_mission(self):
        with self.assertRaises(ActionNonAutorisee):
            _creer(self.agent, self.tournee, self.reservation, [self.agent])

    def test_m2_reservation_en_attente_refusee(self):
        en_attente = creer_reservation(creer_client(), date=dans(2))
        with self.assertRaises(ErreurMetier) as contexte:
            _creer(self.chef, self.tournee, en_attente, [self.agent])
        self.assertEqual(contexte.exception.champ, 'reservation')

    def test_m2_reservation_annulee_ou_terminee_refusee(self):
        for statut in (StatutReservation.ANNULEE, StatutReservation.TERMINEE):
            reservation = creer_reservation(creer_client(), date=dans(2), statut=statut)
            with self.assertRaises(ErreurMetier) as contexte:
                _creer(self.chef, self.tournee, reservation, [self.agent])
            self.assertEqual(contexte.exception.champ, 'reservation')

    def test_m2_reservation_deja_planifiee_refusee(self):
        _creer(self.chef, self.tournee, self.reservation, [self.agent])
        with self.assertRaises(ErreurMetier) as contexte:
            _creer(self.chef, self.tournee, self.reservation, [creer_agent()])
        self.assertEqual(contexte.exception.champ, 'reservation')
        self.assertEqual(Mission.objects.count(), 1)

    def test_m2_date_de_reservation_differente_de_la_tournee_refusee(self):
        autre_jour = reservation_confirmee(dans(3))
        with self.assertRaises(ErreurMetier) as contexte:
            _creer(self.chef, self.tournee, autre_jour, [self.agent])
        self.assertEqual(contexte.exception.champ, 'reservation')

    def test_m3_au_moins_un_agent(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _creer(self.chef, self.tournee, self.reservation, [])
        self.assertEqual(contexte.exception.champ, 'agents')
        self.assertFalse(Mission.objects.exists())

    def test_m3_un_agent_deja_pris_au_meme_creneau_le_meme_jour_est_refuse(self):
        _creer(self.chef, self.tournee, self.reservation, [self.agent])
        meme_creneau = reservation_confirmee(dans(2), Creneau.MATIN)
        with self.assertRaises(ErreurMetier) as contexte:
            _creer(self.chef, self.tournee, meme_creneau, [creer_agent(), self.agent])
        self.assertEqual(contexte.exception.champ, 'agents')
        self.assertEqual(Mission.objects.count(), 1)

    def test_m3_meme_jour_mais_creneau_different_est_accepte(self):
        _creer(self.chef, self.tournee, self.reservation, [self.agent])
        soir = reservation_confirmee(dans(2), Creneau.SOIR)
        mission = _creer(self.chef, self.tournee, soir, [self.agent])
        self.assertIn(self.agent, mission.agents.all())

    def test_m3_meme_creneau_un_autre_jour_est_accepte(self):
        _creer(self.chef, self.tournee, self.reservation, [self.agent])
        autre_tournee = creer_tournee(self.chef, dans(3))
        lendemain = reservation_confirmee(dans(3), Creneau.MATIN)
        mission = _creer(self.chef, autre_tournee, lendemain, [self.agent])
        self.assertIn(self.agent, mission.agents.all())

    def test_m3_une_mission_dont_la_reservation_est_annulee_ne_bloque_plus_l_agent(self):
        ancienne = _creer(self.chef, self.tournee, self.reservation, [self.agent])
        ancienne.reservation.statut = StatutReservation.ANNULEE
        ancienne.reservation.save(update_fields=['statut'])
        nouvelle = reservation_confirmee(dans(2), Creneau.MATIN)
        mission = _creer(self.chef, self.tournee, nouvelle, [self.agent])
        self.assertIn(self.agent, mission.agents.all())

    def test_m3_un_chef_peut_s_affecter_lui_meme(self):
        mission = _creer(self.chef, self.tournee, self.reservation, [self.chef])
        self.assertEqual(list(mission.agents.all()), [self.chef])


class ModificationAgentsTests(TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.tournee = creer_tournee(self.chef, dans(2))
        self.agent = creer_agent()
        self.mission = creer_mission(self.tournee, [self.agent])

    def test_m4_le_chef_remplace_la_liste_des_agents(self):
        nouveau = creer_agent()
        service.modifier_agents(self.mission, chef=self.chef, agents=[nouveau])
        self.assertEqual(list(self.mission.agents.all()), [nouveau])
        self.assertEqual(Realise.objects.filter(mission=self.mission).count(), 1)

    def test_m4_on_peut_garder_un_agent_deja_affecte(self):
        service.modifier_agents(self.mission, chef=self.chef, agents=[self.agent, creer_agent()])
        self.assertEqual(self.mission.agents.count(), 2)

    def test_m4_un_autre_chef_n_a_pas_le_droit(self):
        with self.assertRaises(ActionNonAutorisee):
            service.modifier_agents(self.mission, chef=creer_chef(), agents=[creer_agent()])
        self.assertEqual(list(self.mission.agents.all()), [self.agent])

    def test_m4_refuse_une_fois_la_mission_demarree(self):
        from django.utils import timezone
        self.mission.demarree_le = timezone.now()
        self.mission.photo_avant = 'missions/photos/avant.png'
        self.mission.save()
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_agents(self.mission, chef=self.chef, agents=[creer_agent()])
        self.assertIsNone(contexte.exception.champ)
        self.assertEqual(list(self.mission.agents.all()), [self.agent])

    def test_m4_m3_au_moins_un_agent(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_agents(self.mission, chef=self.chef, agents=[])
        self.assertEqual(contexte.exception.champ, 'agents')
        self.assertEqual(list(self.mission.agents.all()), [self.agent])

    def test_m4_m3_conflit_avec_une_autre_mission_refuse_et_liste_conservee(self):
        occupe = creer_agent()
        creer_mission(
            creer_tournee(self.chef, dans(2)), [occupe],
            reservation_confirmee(dans(2), Creneau.MATIN),
        )
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_agents(self.mission, chef=self.chef, agents=[occupe])
        self.assertEqual(contexte.exception.champ, 'agents')
        self.assertEqual(list(self.mission.agents.all()), [self.agent])

    def test_m4_la_mission_ne_entre_pas_en_conflit_avec_elle_meme(self):
        service.modifier_agents(self.mission, chef=self.chef, agents=[self.agent])
        self.assertEqual(list(self.mission.agents.all()), [self.agent])


class VisibiliteMissionsTests(TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.autre_chef = creer_chef()
        self.agent = creer_agent()
        self.client_hygie = creer_client()
        reservation = reservation_confirmee(dans(2), client=self.client_hygie)
        self.mission = creer_mission(
            creer_tournee(self.chef, dans(2)), [self.agent], reservation,
        )
        self.mission_autre = creer_mission(creer_tournee(self.autre_chef, dans(2)), [creer_agent()])

    def _visibles(self, utilisateur):
        return set(service.missions_accessibles(utilisateur))

    def test_l_agent_laveur_voit_ses_missions_seulement(self):
        self.assertEqual(self._visibles(self.agent.utilisateur), {self.mission})

    def test_le_chef_voit_les_missions_de_ses_tournees(self):
        self.assertEqual(self._visibles(self.chef.utilisateur), {self.mission})

    def test_le_chef_voit_aussi_les_missions_ou_il_est_affecte(self):
        service.modifier_agents(
            self.mission_autre, chef=self.autre_chef, agents=[self.chef],
        )
        self.assertEqual(self._visibles(self.chef.utilisateur), {self.mission, self.mission_autre})

    def test_le_client_voit_les_missions_de_ses_reservations(self):
        self.assertEqual(self._visibles(self.client_hygie.utilisateur), {self.mission})

    def test_un_autre_client_ne_voit_rien(self):
        self.assertEqual(self._visibles(creer_client().utilisateur), set())

    def test_l_administrateur_voit_toutes_les_missions(self):
        admin = creer_administrateur(GROUPE_MISSIONS)
        self.assertEqual(self._visibles(admin.utilisateur), {self.mission, self.mission_autre})

    def test_une_mission_a_deux_agents_n_apparait_qu_une_fois(self):
        service.modifier_agents(self.mission, chef=self.chef, agents=[self.agent, self.chef])
        self.assertEqual(service.missions_accessibles(self.chef.utilisateur).count(), 1)
