"""Exécution (Réf. 39) : règles M5 et M6, RG2, RG7."""
import datetime
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.missions.models import Mission
from apps.missions.services import execution as service
from apps.missions.services.exceptions import ActionNonAutorisee
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    StockageTemporaireMixin, aujourd_hui, creer_agent, creer_chef, creer_mission, creer_png,
    creer_png_lourd, creer_tournee, reservation_confirmee,
)


class _ExecutionBase(StockageTemporaireMixin, TestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.agent = creer_agent()
        self.reservation = reservation_confirmee(aujourd_hui())
        self.tournee = creer_tournee(self.chef, aujourd_hui())
        self.mission = creer_mission(self.tournee, [self.agent], self.reservation)

    def demarrer(self, utilisateur=None, photo=None):
        return service.demarrer_mission(
            self.mission, utilisateur=utilisateur or self.agent.utilisateur,
            photo_avant=photo if photo is not None else creer_png(),
        )

    def terminer(self, utilisateur=None, photo=None):
        return service.terminer_mission(
            self.mission, utilisateur=utilisateur or self.agent.utilisateur,
            photo_apres=photo if photo is not None else creer_png(),
        )


class DemarrageMissionTests(_ExecutionBase):

    def test_m5_un_agent_affecte_demarre_la_mission(self):
        mission = self.demarrer()
        self.assertEqual(mission.statut, 'en_cours')
        self.assertIsNotNone(mission.demarree_le)
        self.assertTrue(mission.photo_avant)

    def test_m5_le_chef_de_la_tournee_demarre_meme_sans_etre_affecte(self):
        mission = self.demarrer(self.chef.utilisateur)
        self.assertEqual(mission.statut, 'en_cours')

    def test_m5_un_agent_non_affecte_n_a_pas_le_droit(self):
        with self.assertRaises(ActionNonAutorisee):
            self.demarrer(creer_agent().utilisateur)
        self.assertIsNone(Mission.objects.get(pk=self.mission.pk).demarree_le)

    def test_m5_un_autre_chef_n_a_pas_le_droit(self):
        with self.assertRaises(ActionNonAutorisee):
            self.demarrer(creer_chef().utilisateur)

    def test_m5_un_utilisateur_sans_profil_agent_n_a_pas_le_droit(self):
        from .fabriques import creer_client
        with self.assertRaises(ActionNonAutorisee):
            self.demarrer(creer_client().utilisateur)

    def test_rg7_une_mission_deja_demarree_ne_redemarre_pas(self):
        self.demarrer()
        with self.assertRaises(ErreurMetier) as contexte:
            self.demarrer()
        self.assertIsNone(contexte.exception.champ)

    def test_rg2_photo_avant_obligatoire(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.demarrer_mission(
                self.mission, utilisateur=self.agent.utilisateur, photo_avant=None,
            )
        self.assertEqual(contexte.exception.champ, 'photo_avant')
        self.assertIsNone(Mission.objects.get(pk=self.mission.pk).demarree_le)

    def test_photo_de_plus_de_10_mo_refusee(self):
        trop_lourde = creer_png_lourd(service.TAILLE_MAX_PHOTO + 1)
        with self.assertRaises(ErreurMetier) as contexte:
            self.demarrer(photo=trop_lourde)
        self.assertEqual(contexte.exception.champ, 'photo_avant')

    def test_la_taille_maximale_est_de_10_mo_decision_du_22_12_2026(self):
        self.assertEqual(service.TAILLE_MAX_PHOTO, 10 * 1024 * 1024)

    def test_photo_de_9_mo_acceptee_et_de_11_mo_refusee(self):
        mission = self.demarrer(photo=creer_png_lourd(9 * 1024 * 1024))
        self.assertEqual(mission.statut, 'en_cours')
        with self.assertRaises(ErreurMetier):
            service._verifier_photo(creer_png_lourd(11 * 1024 * 1024), 'photo_avant')

    def test_photo_de_exactement_10_mo_acceptee(self):
        mission = self.demarrer(photo=creer_png_lourd(service.TAILLE_MAX_PHOTO))
        self.assertEqual(mission.statut, 'en_cours')

    def test_m5_pas_avant_le_jour_de_la_reservation(self):
        reservation = reservation_confirmee(aujourd_hui() + datetime.timedelta(days=1))
        mission = creer_mission(self.tournee, [self.agent], reservation)
        with self.assertRaises(ErreurMetier) as contexte:
            service.demarrer_mission(
                mission, utilisateur=self.agent.utilisateur, photo_avant=creer_png(),
            )
        self.assertIsNone(contexte.exception.champ)
        self.assertIsNone(Mission.objects.get(pk=mission.pk).demarree_le)

    def test_m5_le_jour_suivant_la_date_la_mission_peut_encore_demarrer(self):
        demain = timezone.localdate() + datetime.timedelta(days=1)
        with mock.patch('apps.missions.services.execution.timezone.localdate', return_value=demain):
            self.assertEqual(self.demarrer().statut, 'en_cours')

    def test_m5_reservation_annulee_refus(self):
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        with self.assertRaises(ErreurMetier) as contexte:
            self.demarrer()
        self.assertIsNone(contexte.exception.champ)
        self.assertIsNone(Mission.objects.get(pk=self.mission.pk).demarree_le)


class TerminaisonMissionTests(_ExecutionBase):

    def setUp(self):
        super().setUp()
        self.demarrer()

    def test_m6_terminer_termine_aussi_la_reservation(self):
        mission = self.terminer()
        self.reservation.refresh_from_db()
        self.assertEqual(mission.statut, 'terminee')
        self.assertIsNotNone(mission.terminee_le)
        self.assertTrue(mission.photo_apres)
        self.assertEqual(self.reservation.statut, StatutReservation.TERMINEE)

    def test_m6_le_chef_de_la_tournee_peut_terminer(self):
        self.assertEqual(self.terminer(self.chef.utilisateur).statut, 'terminee')

    def test_m6_un_agent_non_affecte_n_a_pas_le_droit(self):
        with self.assertRaises(ActionNonAutorisee):
            self.terminer(creer_agent().utilisateur)

    def test_rg7_une_mission_planifiee_ne_se_termine_pas(self):
        autre = creer_mission(self.tournee, [self.agent], reservation_confirmee(aujourd_hui()))
        with self.assertRaises(ErreurMetier) as contexte:
            service.terminer_mission(
                autre, utilisateur=self.agent.utilisateur, photo_apres=creer_png(),
            )
        self.assertIsNone(contexte.exception.champ)

    def test_rg7_une_mission_terminee_ne_se_termine_pas_deux_fois(self):
        self.terminer()
        with self.assertRaises(ErreurMetier):
            self.terminer()

    def test_rg2_photo_apres_obligatoire(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.terminer_mission(
                self.mission, utilisateur=self.agent.utilisateur, photo_apres=None,
            )
        self.assertEqual(contexte.exception.champ, 'photo_apres')

    def test_photo_apres_de_plus_de_10_mo_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self.terminer(photo=creer_png_lourd(service.TAILLE_MAX_PHOTO + 1))
        self.assertEqual(contexte.exception.champ, 'photo_apres')

    def test_m6_reservation_annulee_entre_temps_rien_n_est_enregistre(self):
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        with self.assertRaises(ErreurMetier):
            self.terminer()
        mission = Mission.objects.get(pk=self.mission.pk)
        self.assertIsNone(mission.terminee_le)
        self.assertFalse(mission.photo_apres)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.ANNULEE)

    def test_m6_si_la_terminaison_de_la_reservation_echoue_la_mission_reste_en_cours(self):
        with mock.patch(
            'apps.missions.services.execution.terminer_reservation',
            side_effect=ErreurMetier("refus"),
        ):
            with self.assertRaises(ErreurMetier):
                self.terminer()
        self.assertEqual(Mission.objects.get(pk=self.mission.pk).statut, 'en_cours')
