"""Modification d'un avis pendant 48 h (E6) et modération (E7), décision du 22/12/2026."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from apps.evaluations.models import Avis
from apps.evaluations.services import avis as service_avis
from apps.evaluations.tests.fabriques import (
    creer_avis, creer_chef_equipe, creer_mission, creer_tournee,
)
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import creer_agent, creer_client


class ModificationAvisTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.avis = creer_avis(creer_mission(self.client_hygie), note=3, commentaire='Moyen')

    def _vieillir(self, delai):
        Avis.objects.filter(pk=self.avis.pk).update(cree_le=timezone.now() - delai)

    def test_le_delai_est_de_48_heures(self):
        self.assertEqual(service_avis.DELAI_MODIFICATION_AVIS, timedelta(hours=48))

    def test_e6_l_auteur_modifie_note_et_commentaire(self):
        avis = service_avis.modifier_avis(self.client_hygie, self.avis, note=5, commentaire='Mieux')
        avis.refresh_from_db()
        self.assertEqual((avis.note, avis.commentaire), (5, 'Mieux'))
        self.assertIsNotNone(avis.modifie_le)

    def test_e6_modification_partielle_conserve_l_autre_champ(self):
        avis = service_avis.modifier_avis(self.client_hygie, self.avis, commentaire='')
        self.assertEqual((avis.note, avis.commentaire), (3, ''))

    def test_e6_aucun_champ_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.modifier_avis(self.client_hygie, self.avis, mission=1)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_RIEN_A_MODIFIER)

    def test_e6_note_invalide_refusee_sur_le_champ_note(self):
        for note in (0, 6, 2.5, '4', None, True):
            with self.subTest(note=note):
                with self.assertRaises(ErreurMetier) as contexte:
                    service_avis.modifier_avis(self.client_hygie, self.avis, note=note)
                self.assertEqual(contexte.exception.champ, 'note')
        self.assertEqual(Avis.objects.get(pk=self.avis.pk).note, 3)

    def test_e6_dans_le_delai_a_47_heures(self):
        self._vieillir(timedelta(hours=47))
        self.assertEqual(service_avis.modifier_avis(self.client_hygie, self.avis, note=4).note, 4)

    def test_e6_exactement_48_heures_encore_modifiable_horloge_simulee(self):
        maintenant = self.avis.cree_le + service_avis.DELAI_MODIFICATION_AVIS
        with mock.patch('apps.evaluations.services.avis.timezone.now', return_value=maintenant):
            self.assertEqual(service_avis.modifier_avis(self.client_hygie, self.avis, note=1).note, 1)

    def test_e6_apres_48_heures_refuse_en_conflit(self):
        self._vieillir(timedelta(hours=48, seconds=1))
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.modifier_avis(self.client_hygie, self.avis, note=4)
        self.assertIsNone(contexte.exception.champ)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_DELAI_ECOULE)
        self.assertEqual(Avis.objects.get(pk=self.avis.pk).note, 3)

    def test_e6_un_autre_client_est_traite_comme_inexistant(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.modifier_avis(creer_client(), self.avis, note=4)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_AVIS_INCONNU)

    def test_e6_un_avis_masque_n_est_plus_modifiable(self):
        service_avis.masquer_avis(self.avis, 'Hors sujet')
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.modifier_avis(self.client_hygie, self.avis, note=4)
        self.assertEqual(contexte.exception.message, service_avis.MESSAGE_AVIS_MASQUE)

    def test_e6_un_avis_reaffiche_redevient_modifiable(self):
        service_avis.masquer_avis(self.avis)
        service_avis.afficher_avis(self.avis)
        self.assertEqual(service_avis.modifier_avis(self.client_hygie, self.avis, note=2).note, 2)


class ModerationAvisTests(TestCase):

    def setUp(self):
        self.avis = creer_avis(creer_mission(creer_client()))

    def test_e7_masquer_renseigne_date_et_motif(self):
        avis = service_avis.masquer_avis(self.avis, '  Propos injurieux ')
        avis.refresh_from_db()
        self.assertTrue(avis.masque)
        self.assertIsNotNone(avis.masque_le)
        self.assertEqual(avis.motif_masquage, 'Propos injurieux')

    def test_e7_le_motif_est_facultatif(self):
        self.assertEqual(service_avis.masquer_avis(self.avis).motif_masquage, '')

    def test_e7_motif_limite_a_255_caracteres(self):
        service_avis.masquer_avis(self.avis, 'x' * 255)
        with self.assertRaises(ErreurMetier) as contexte:
            service_avis.masquer_avis(creer_avis(creer_mission(creer_client())), 'x' * 256)
        self.assertEqual(contexte.exception.champ, 'motif')

    def test_e7_remasquer_garde_la_date_initiale(self):
        premiere = service_avis.masquer_avis(self.avis, 'A').masque_le
        self.assertEqual(service_avis.masquer_avis(self.avis).masque_le, premiere)
        self.assertEqual(self.avis.motif_masquage, 'A')

    def test_e7_afficher_efface_le_masquage(self):
        service_avis.masquer_avis(self.avis, 'A')
        avis = service_avis.afficher_avis(self.avis)
        avis.refresh_from_db()
        self.assertEqual((avis.masque, avis.masque_le, avis.motif_masquage), (False, None, ''))

    def test_e7_avis_accessibles_exclut_les_masques_pour_les_agents_seulement(self):
        agent, chef = creer_agent(), creer_chef_equipe()
        mission = creer_mission(creer_client(), tournee=creer_tournee(chef), agents=[agent])
        avis = creer_avis(mission)
        service_avis.masquer_avis(avis)
        for profil in (agent, chef):
            self.assertFalse(service_avis.avis_accessibles(profil.utilisateur).exists())
        proprietaire = mission.reservation.client
        self.assertTrue(service_avis.avis_accessibles(proprietaire.utilisateur).exists())
