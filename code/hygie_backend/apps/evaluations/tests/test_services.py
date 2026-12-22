"""Règles E1 à E5 des services d'évaluation, avec chaque refus."""
from unittest import mock

from django.db import IntegrityError
from django.test import TestCase

from apps.evaluations.models import Avis, Signalement
from apps.evaluations.services import avis as service_avis
from apps.evaluations.services import signalements as service_signalements
from apps.evaluations.services.acces import missions_concernees
from apps.evaluations.tests.fabriques import (
    GROUPE_EVALUATIONS, creer_avis, creer_chef_equipe, creer_mission, creer_signalement,
    creer_tournee,
)
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import (
    creer_administrateur, creer_agent, creer_client, creer_superuser,
)


class DepotAvisTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.mission = creer_mission(self.client_hygie)

    def test_e1_le_proprietaire_depose_un_avis_sur_une_mission_terminee(self):
        avis = service_avis.deposer_avis(self.client_hygie, self.mission, 5, 'Parfait')
        self.assertEqual((avis.note, avis.commentaire, avis.mission), (5, 'Parfait', self.mission))

    def test_e1_le_commentaire_est_facultatif(self):
        avis = service_avis.deposer_avis(self.client_hygie, self.mission, 3)
        self.assertEqual(avis.commentaire, '')

    def test_e1_les_bornes_1_et_5_sont_acceptees(self):
        for note in (1, 5):
            mission = creer_mission(self.client_hygie)
            self.assertEqual(service_avis.deposer_avis(self.client_hygie, mission, note).note, note)

    def test_e1_note_hors_bornes_ou_invalide_refusee(self):
        for note in (0, 6, -1, 2.5, '4', None, True):
            with self.subTest(note=note):
                with self.assertRaises(ErreurMetier) as contexte:
                    service_avis.deposer_avis(self.client_hygie, self.mission, note)
                self.assertEqual(contexte.exception.champ, 'note')
        self.assertFalse(Avis.objects.exists())

    def test_e1_mission_d_un_autre_client_traitee_comme_inexistante(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.deposer_avis(creer_client(), self.mission, 4)
        self.assertEqual(contexte.exception.champ, 'mission')

    def test_e1_mission_non_terminee_refusee(self):
        for etat in ('planifiee', 'en_cours'):
            with self.subTest(etat=etat):
                mission = creer_mission(self.client_hygie, etat=etat)
                with self.assertRaises(ErreurMetier) as contexte:
                    service_avis.deposer_avis(self.client_hygie, mission, 4)
                self.assertIsNone(contexte.exception.champ)

    def test_e1_un_seul_avis_par_mission(self):
        creer_avis(self.mission)
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.deposer_avis(self.client_hygie, self.mission, 2)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_DOUBLON)
        self.assertEqual(Avis.objects.count(), 1)

    def test_e1_depot_simultane_rattrape_par_la_contrainte_en_base(self):
        with mock.patch.object(Avis.objects, 'create', side_effect=IntegrityError):
            with self.assertRaises(ErreurMetier) as contexte:
                service_avis.deposer_avis(self.client_hygie, self.mission, 4)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_DOUBLON)

    def test_e2_aucune_fonction_de_modification_ou_suppression(self):
        noms = [nom for nom in dir(service_avis) if nom.startswith(('modifier', 'supprimer'))]
        self.assertEqual(noms, [])


class CreationSignalementTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.agent = creer_agent()
        self.chef = creer_chef_equipe()
        self.mission = creer_mission(
            self.client_hygie, etat='en_cours', tournee=creer_tournee(self.chef), agents=[self.agent],
        )

    def test_e3_le_client_proprietaire_cree_un_signalement_de_type_client(self):
        s = service_signalements.creer_signalement(self.client_hygie.utilisateur, self.mission, 'Rayure')
        self.assertEqual(s.type_signalement, 'client')

    def test_e3_l_agent_affecte_cree_un_signalement_de_type_agent(self):
        s = service_signalements.creer_signalement(self.agent.utilisateur, self.mission, "Pas d'eau")
        self.assertEqual(s.type_signalement, 'agent')

    def test_e3_le_chef_createur_de_la_tournee_cree_un_signalement_de_type_agent(self):
        s = service_signalements.creer_signalement(self.chef.utilisateur, self.mission, 'Retard')
        self.assertEqual(s.type_signalement, 'agent')

    def test_e3_autre_client_autre_agent_et_autre_chef_traites_comme_mission_inexistante(self):
        for utilisateur in (creer_client().utilisateur, creer_agent().utilisateur,
                            creer_chef_equipe().utilisateur):
            with self.subTest(utilisateur=utilisateur.username):
                with self.assertRaises(ErreurMetier) as contexte:
                    service_signalements.creer_signalement(utilisateur, self.mission, 'x')
                self.assertEqual(contexte.exception.champ, 'mission')

    def test_e3_administrateur_et_compte_sans_profil_refuses(self):
        for utilisateur in (creer_administrateur().utilisateur, creer_superuser()):
            with self.subTest(utilisateur=utilisateur.username):
                with self.assertRaises(ErreurMetier) as contexte:
                    service_signalements.creer_signalement(utilisateur, self.mission, 'x')
                self.assertEqual(contexte.exception.message, service_signalements.MESSAGE_AUTEUR_REFUSE)
        self.assertFalse(Signalement.objects.exists())

    def test_e4_mission_planifiee_refusee(self):
        planifiee = creer_mission(self.client_hygie, etat='planifiee')
        with self.assertRaises(ErreurMetier) as contexte:
            service_signalements.creer_signalement(self.client_hygie.utilisateur, planifiee, 'x')
        self.assertEqual(contexte.exception.message, service_signalements.MESSAGE_MISSION_NON_DEMARREE)

    def test_e4_signalement_possible_apres_la_fin_de_la_mission(self):
        terminee = creer_mission(self.client_hygie, etat='terminee')
        s = service_signalements.creer_signalement(self.client_hygie.utilisateur, terminee, 'Tardif')
        self.assertEqual(s.mission, terminee)

    def test_e4_description_vide_ou_blanche_refusee(self):
        for description in ('', '   \n\t ', None):
            with self.subTest(description=description):
                with self.assertRaises(ErreurMetier) as contexte:
                    service_signalements.creer_signalement(
                        self.client_hygie.utilisateur, self.mission, description)
                self.assertEqual(contexte.exception.champ, 'description')

    def test_e4_description_limitee_a_2000_caracteres_apres_suppression_des_espaces(self):
        limite = 'é' * 2000
        s = service_signalements.creer_signalement(
            self.client_hygie.utilisateur, self.mission, f'  {limite}  ')
        self.assertEqual(s.description, limite)
        with self.assertRaises(ErreurMetier) as contexte:
            service_signalements.creer_signalement(
                self.client_hygie.utilisateur, self.mission, limite + 'a')
        self.assertEqual(contexte.exception.champ, 'description')

    def test_e4_caracteres_speciaux_conserves(self):
        texte = "L'écran 🚗 <b>\"x\"</b> ' OR 1=1 ;--"
        s = service_signalements.creer_signalement(self.client_hygie.utilisateur, self.mission, texte)
        self.assertEqual(s.description, texte)

    def test_e5_aucune_fonction_de_modification_ou_suppression(self):
        noms = [n for n in dir(service_signalements) if n.startswith(('modifier', 'supprimer'))]
        self.assertEqual(noms, [])


class VisibiliteTests(TestCase):

    def test_missions_concernees_par_role(self):
        client, agent, chef = creer_client(), creer_agent(), creer_chef_equipe()
        affectee = creer_mission(client, agents=[agent])
        de_la_tournee = creer_mission(creer_client(), tournee=creer_tournee(chef))
        etrangere = creer_mission(creer_client())
        self.assertEqual(list(missions_concernees(client.utilisateur)), [affectee])
        self.assertEqual(list(missions_concernees(agent.utilisateur)), [affectee])
        self.assertEqual(list(missions_concernees(chef.utilisateur)), [de_la_tournee])
        self.assertNotIn(etrangere, missions_concernees(agent.utilisateur))
        self.assertFalse(missions_concernees(creer_administrateur().utilisateur).exists())

    def test_un_chef_createur_et_affecte_ne_voit_la_mission_qu_une_fois(self):
        chef = creer_chef_equipe()
        mission = creer_mission(creer_client(), tournee=creer_tournee(chef), agents=[chef])
        self.assertEqual(list(missions_concernees(chef.utilisateur)), [mission])

    def test_administrateur_sans_groupe_ne_voit_rien_avec_groupe_voit_tout(self):
        creer_avis(creer_mission(creer_client()))
        creer_signalement(creer_mission(creer_client()))
        sans = creer_administrateur().utilisateur
        avec = creer_administrateur(GROUPE_EVALUATIONS).utilisateur
        self.assertEqual(service_avis.avis_accessibles(sans).count(), 0)
        self.assertEqual(service_signalements.signalements_accessibles(sans).count(), 0)
        self.assertEqual(service_avis.avis_accessibles(avec).count(), 1)
        self.assertEqual(service_signalements.signalements_accessibles(avec).count(), 1)
