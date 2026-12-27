"""Règles V1 et V2 du service véhicules (services/vehicules.py)."""
from django.test import TestCase

from apps.reservations.models import Vehicule
from apps.reservations.services import vehicules as service
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    creer_administrateur, creer_agent, creer_client, creer_reservation, creer_type_vehicule,
    creer_vehicule, GROUPE_VEHICULES,
)


class NormalisationImmatriculationTests(TestCase):
    """V1 : espaces supprimés, majuscules, tirets conservés, aucun format imposé."""

    def test_supprime_tous_les_espaces_et_met_en_majuscules(self):
        self.assertEqual(service.normaliser_immatriculation(' ab 12\t34\u00a0ci '), 'AB1234CI')

    def test_conserve_les_tirets(self):
        self.assertEqual(service.normaliser_immatriculation('ab-123-cd'), 'AB-123-CD')

    def test_immatriculation_vide_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.valider_immatriculation('   ')
        self.assertEqual(contexte.exception.champ, 'immatriculation')

    def test_immatriculation_trop_longue_apres_normalisation_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.valider_immatriculation('A' * 21)
        self.assertEqual(contexte.exception.champ, 'immatriculation')

    def test_longueur_maximale_acceptee(self):
        self.assertEqual(service.valider_immatriculation('a' * 20), 'A' * 20)


class CreationVehiculeTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()

    def test_creation_enregistre_l_immatriculation_normalisee(self):
        vehicule = service.creer_vehicule(
            client=self.client_hygie, immatriculation='ab 1234 ci',
            type_vehicule=creer_type_vehicule(),
        )
        self.assertEqual(vehicule.immatriculation, 'AB1234CI')
        self.assertEqual(vehicule.client, self.client_hygie)

    def test_doublon_chez_le_meme_client_refuse_meme_ecrit_autrement(self):
        creer_vehicule(self.client_hygie, immatriculation='AB1234CI')
        with self.assertRaises(ErreurMetier) as contexte:
            service.creer_vehicule(
                client=self.client_hygie, immatriculation='ab 1234 ci',
                type_vehicule=creer_type_vehicule(),
            )
        self.assertEqual(contexte.exception.champ, 'immatriculation')
        self.assertEqual(Vehicule.objects.count(), 1)

    def test_meme_plaque_chez_deux_clients_differents_acceptee(self):
        creer_vehicule(self.client_hygie, immatriculation='AB1234CI')
        vehicule = service.creer_vehicule(
            client=creer_client(), immatriculation='AB1234CI', type_vehicule=creer_type_vehicule(),
        )
        self.assertIsNotNone(vehicule.pk)


class ModificationVehiculeTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.vehicule = creer_vehicule(self.client_hygie, immatriculation='AB1234CI')

    def test_modification_vers_une_plaque_deja_enregistree_refusee(self):
        creer_vehicule(self.client_hygie, immatriculation='XY9999CI')
        with self.assertRaises(ErreurMetier):
            service.modifier_vehicule(self.vehicule, immatriculation='xy 9999 ci')
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.immatriculation, 'AB1234CI')

    def test_reenvoyer_sa_propre_plaque_n_est_pas_un_doublon(self):
        service.modifier_vehicule(self.vehicule, immatriculation='ab 1234 ci')
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.immatriculation, 'AB1234CI')

    def test_seul_le_type_peut_changer(self):
        utilitaire = creer_type_vehicule('Utilitaire')
        service.modifier_vehicule(self.vehicule, type_vehicule=utilitaire)
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.type_vehicule, utilitaire)
        self.assertEqual(self.vehicule.immatriculation, 'AB1234CI')


class SuppressionVehiculeTests(TestCase):
    """V2 : un véhicule lié à des réservations ne peut pas être supprimé."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.vehicule = creer_vehicule(self.client_hygie)

    def test_suppression_sans_reservation_acceptee(self):
        service.supprimer_vehicule(self.vehicule)
        self.assertFalse(Vehicule.objects.filter(pk=self.vehicule.pk).exists())

    def test_suppression_refusee_si_des_reservations_le_referencent(self):
        creer_reservation(self.client_hygie, vehicule=self.vehicule)
        with self.assertRaises(ErreurMetier) as contexte:
            service.supprimer_vehicule(self.vehicule)
        self.assertIsNone(contexte.exception.champ)
        self.assertTrue(Vehicule.objects.filter(pk=self.vehicule.pk).exists())


class VehiculesAccessiblesTests(TestCase):

    def setUp(self):
        self.client_a = creer_client()
        self.client_b = creer_client()
        self.vehicule_a = creer_vehicule(self.client_a)
        self.vehicule_b = creer_vehicule(self.client_b)

    def test_un_client_ne_voit_que_ses_vehicules(self):
        visibles = service.vehicules_accessibles(self.client_a.utilisateur)
        self.assertQuerySetEqual(visibles, [self.vehicule_a])

    def test_un_administrateur_voit_tous_les_vehicules(self):
        admin = creer_administrateur(GROUPE_VEHICULES)
        visibles = service.vehicules_accessibles(admin.utilisateur)
        self.assertEqual(set(visibles), {self.vehicule_a, self.vehicule_b})

    def test_un_agent_ne_voit_aucun_vehicule(self):
        self.assertFalse(service.vehicules_accessibles(creer_agent().utilisateur).exists())
