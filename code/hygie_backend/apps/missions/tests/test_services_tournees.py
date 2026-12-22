"""Tournées (Réf. 37) : règle M1 et visibilité."""
from django.test import TestCase

from apps.missions.models import Tournee
from apps.missions.services import tournees as service
from apps.missions.services.exceptions import ActionNonAutorisee
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    GROUPE_MISSIONS, aujourd_hui, creer_administrateur, creer_agent, creer_chef, creer_client,
    creer_superuser, creer_tournee, dans,
)


class CreationTourneeTests(TestCase):

    def test_m1_un_chef_cree_une_tournee_dont_il_est_le_createur(self):
        chef = creer_chef()
        tournee = service.creer_tournee(createur=chef, date_tournee=dans(3))
        self.assertEqual(tournee.createur, chef)
        self.assertEqual(tournee.date_tournee, dans(3))

    def test_m1_la_date_d_aujourd_hui_est_acceptee(self):
        tournee = service.creer_tournee(createur=creer_chef(), date_tournee=aujourd_hui())
        self.assertEqual(tournee.date_tournee, aujourd_hui())

    def test_m1_une_date_passee_est_refusee_sur_le_champ(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.creer_tournee(createur=creer_chef(), date_tournee=dans(-1))
        self.assertEqual(contexte.exception.champ, 'date_tournee')
        self.assertFalse(Tournee.objects.exists())

    def test_m1_un_agent_laveur_ne_cree_pas_de_tournee(self):
        with self.assertRaises(ActionNonAutorisee):
            service.creer_tournee(createur=creer_agent(), date_tournee=dans(3))
        self.assertFalse(Tournee.objects.exists())


class VisibiliteTourneesTests(TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.autre_chef = creer_chef()
        self.tournee = creer_tournee(self.chef)
        self.tournee_autre = creer_tournee(self.autre_chef)

    def test_le_chef_ne_voit_que_ses_tournees(self):
        visibles = service.tournees_accessibles(self.chef.utilisateur)
        self.assertEqual(list(visibles), [self.tournee])

    def test_l_administrateur_voit_toutes_les_tournees(self):
        admin = creer_administrateur(GROUPE_MISSIONS)
        self.assertEqual(service.tournees_accessibles(admin.utilisateur).count(), 2)

    def test_agent_client_et_compte_sans_profil_ne_voient_rien(self):
        for utilisateur in (creer_agent().utilisateur, creer_client().utilisateur):
            self.assertFalse(service.tournees_accessibles(utilisateur).exists())

    def test_le_superuser_voit_toutes_les_tournees(self):
        self.assertEqual(service.tournees_accessibles(creer_superuser()).count(), 2)
