"""
Paiements plafonnés au montant de la réservation (P2, décision du 26/12/2026) et paiement du
forfait mensuel des abonnements (PA1 à PA4).
"""
import datetime
from decimal import Decimal

from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import MoyenPaiement, PaiementAbonnement
from apps.paiements.services import paiements as service_paiements
from apps.paiements.services import paiements_abonnement as service
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import (
    aujourd_hui, creer_abonnement, creer_administrateur, creer_client, creer_formule,
    creer_reservation, creer_superuser, creer_type_vehicule, dans,
)

GROUPE_PAIEMENTS = 'Administrateur - Gérer les paiements'
URL_LISTE = reverse('paiements:paiement-abonnement-list-create')


def _payer_reservation(reservation, montant):
    return service_paiements.enregistrer_paiement(
        reservation=reservation, montant=Decimal(montant),
        mode_paiement=MoyenPaiement.objects.get(code='wave'),
    )


def _payer_mois(abonnement, montant, jour=None):
    return service.enregistrer_paiement_abonnement(
        abonnement=abonnement, date_periode=jour or aujourd_hui(), montant=Decimal(montant),
        mode_paiement=MoyenPaiement.objects.get(code='orange_money'),
    )


class PlafondPaiementReservationTests(APITestCase):
    """P2 : le total payé ne dépasse jamais le montant figé de la réservation."""

    def setUp(self):
        self.reservation = creer_reservation(creer_client(), date=dans(2), montant=Decimal('5000'))

    def test_acompte_puis_solde_exact_acceptes(self):
        _payer_reservation(self.reservation, '2000')
        _payer_reservation(self.reservation, '3000')
        self.assertEqual(service_paiements.montant_deja_paye(self.reservation), Decimal('5000'))

    def test_un_paiement_au_dela_du_reste_est_refuse(self):
        _payer_reservation(self.reservation, '2000')
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_reservation(self.reservation, '3001')
        self.assertEqual(contexte.exception.champ, 'montant')
        self.assertIn('3\u202f000\u00a0FCFA', contexte.exception.message)

    def test_une_reservation_entierement_payee_refuse_un_nouveau_paiement(self):
        _payer_reservation(self.reservation, '5000')
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_reservation(self.reservation, '1')
        self.assertEqual(contexte.exception.champ, 'reservation')

    def test_un_lavage_compris_dans_l_abonnement_n_accepte_aucun_paiement(self):
        compris = creer_reservation(creer_client(), date=dans(2), montant=Decimal('0'))
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_reservation(compris, '1000')
        self.assertEqual(contexte.exception.champ, 'reservation')


class PaiementDuMoisTests(APITestCase):
    """PA1 à PA4 : forfait de 4 lavages à 5 000 FCFA, remise 15 % -> 17 000 FCFA par mois."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.berline = creer_type_vehicule(prix=Decimal('5000'))
        self.abonnement = creer_abonnement(
            self.client_hygie, debut=aujourd_hui(), type_vehicule=self.berline,
            formule=creer_formule(lavages_par_mois=4, remise=Decimal('15')),
        )

    def _lavage_compris(self, jours, **autres):
        return creer_reservation(
            self.client_hygie, date=dans(jours), abonnement=self.abonnement,
            type_vehicule=self.berline, montant=Decimal('0'), **autres,
        )

    def test_pa2_le_mois_regle_est_ramene_a_son_premier_jour(self):
        paiement = _payer_mois(self.abonnement, '17000', jour=dans(5))
        self.assertEqual(paiement.debut_periode, aujourd_hui())

    def test_pa4_le_premier_paiement_confirme_les_lavages_compris_a_venir(self):
        a_venir = self._lavage_compris(2)
        hors_quota = creer_reservation(
            self.client_hygie, date=dans(3), abonnement=self.abonnement, type_vehicule=self.berline,
        )
        paiement = _payer_mois(self.abonnement, '5000')
        self.assertEqual(paiement.reservations_confirmees, [a_venir])
        a_venir.refresh_from_db()
        hors_quota.refresh_from_db()
        self.assertEqual(a_venir.statut, StatutReservation.CONFIRMEE)
        self.assertEqual(hors_quota.statut, StatutReservation.EN_ATTENTE)

    def test_pa4_un_second_paiement_du_mois_ne_reconfirme_rien(self):
        _payer_mois(self.abonnement, '5000')
        self.assertEqual(_payer_mois(self.abonnement, '5000').reservations_confirmees, [])

    def test_pa3_le_total_du_mois_ne_depasse_pas_le_prix_mensuel(self):
        _payer_mois(self.abonnement, '10000')
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_mois(self.abonnement, '7001')
        self.assertEqual(contexte.exception.champ, 'montant')
        _payer_mois(self.abonnement, '7000')
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_mois(self.abonnement, '1')
        self.assertEqual(contexte.exception.champ, 'date_periode')

    def test_pa2_une_date_hors_de_l_abonnement_est_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _payer_mois(self.abonnement, '1000', jour=dans(-1))
        self.assertEqual(contexte.exception.champ, 'date_periode')
        self.assertFalse(PaiementAbonnement.objects.exists())


class PaiementDuMoisApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(self.client_hygie, debut=aujourd_hui())
        self.donnees = {
            'abonnement': self.abonnement.pk, 'date_periode': aujourd_hui().isoformat(),
            'montant': '1000', 'mode_paiement': 'wave',
        }

    def test_le_groupe_gerer_les_paiements_a_les_droits(self):
        groupe = Group.objects.get(name=GROUPE_PAIEMENTS)
        codenames = set(groupe.permissions.values_list('codename', flat=True))
        self.assertLessEqual({'view_paiementabonnement', 'add_paiementabonnement'}, codenames)

    def test_administrateur_habilite_enregistre_le_paiement(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_PAIEMENTS).utilisateur)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['debut_periode'], aujourd_hui().isoformat())
        self.assertEqual(reponse.data['reservations_confirmees'], [])
        self.assertNotIn('date_periode', reponse.data)

    def test_montant_au_dela_du_forfait_400_sur_montant(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_PAIEMENTS).utilisateur)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'montant': '999999'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('montant', reponse.data)

    def test_le_client_lit_seulement_les_siens_et_ne_peut_pas_enregistrer(self):
        _payer_mois(self.abonnement, '1000')
        _payer_mois(creer_abonnement(creer_client(), debut=aujourd_hui()), '1000')
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([p['abonnement'] for p in reponse.data['results']], [self.abonnement.pk])
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)

    def test_administrateur_sans_capacite_refuse(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)


class PaiementDuMoisBackOfficeTests(APITestCase):
    """Saisie du paiement d'un mois dans l'admin Django : mêmes règles que l'API."""

    def setUp(self):
        self.client.force_login(creer_superuser())
        self.abonnement = creer_abonnement(creer_client(), debut=aujourd_hui())
        maintenant = timezone.localtime() - datetime.timedelta(minutes=5)
        self.donnees = {
            'abonnement': self.abonnement.pk, 'date_periode': dans(3).isoformat(),
            'montant': '1000', 'mode_paiement': 'wave',
            'date_paiement_0': maintenant.strftime('%Y-%m-%d'),
            'date_paiement_1': maintenant.strftime('%H:%M:%S'),
        }
        self.url_ajout = reverse('admin:paiements_paiementabonnement_add')

    def test_saisie_ramenee_au_premier_jour_du_mois(self):
        reponse = self.client.post(self.url_ajout, self.donnees)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(PaiementAbonnement.objects.get().debut_periode, aujourd_hui())

    def test_montant_au_dela_du_forfait_refuse_dans_l_admin(self):
        reponse = self.client.post(self.url_ajout, {**self.donnees, 'montant': '999999'})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(PaiementAbonnement.objects.exists())
