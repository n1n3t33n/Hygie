"""Paiements (Réf. 32, 33, 36) : règles P1 à P4 du service, API et back-office."""
import datetime
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import MoyenPaiement, Paiement
from apps.paiements.services import paiements as service
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import (
    aujourd_hui, creer_administrateur, creer_agent, creer_client, creer_reservation,
    creer_superuser, dans,
)

GROUPE_PAIEMENTS = 'Administrateur - Gérer les paiements'
URL_LISTE = reverse('paiements:paiement-list-create')


def _payer(reservation, montant='2000', **autres):
    return service.enregistrer_paiement(
        reservation=reservation, montant=Decimal(montant),
        mode_paiement=MoyenPaiement.objects.get(code='wave'), **autres,
    )


class EnregistrementPaiementTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(self.client_hygie, date=dans(2))

    def test_p4_un_premier_paiement_confirme_la_reservation(self):
        paiement = _payer(self.reservation)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.CONFIRMEE)
        self.assertLessEqual(paiement.date_paiement, timezone.now())

    def test_p2_acompte_puis_solde_acceptes(self):
        _payer(self.reservation, '1000')
        _payer(self.reservation, '4000')
        self.assertEqual(self.reservation.paiements.count(), 2)

    def test_p3_le_solde_d_une_reservation_terminee_est_accepte(self):
        terminee = creer_reservation(self.client_hygie, date=dans(-1), statut=StatutReservation.TERMINEE)
        _payer(terminee)
        terminee.refresh_from_db()
        self.assertEqual(terminee.statut, StatutReservation.TERMINEE)

    def test_p3_une_reservation_annulee_refuse_tout_paiement(self):
        annulee = creer_reservation(self.client_hygie, date=dans(3), statut=StatutReservation.ANNULEE)
        with self.assertRaises(ErreurMetier) as contexte:
            _payer(annulee)
        self.assertEqual(contexte.exception.champ, 'reservation')
        self.assertFalse(Paiement.objects.exists())

    def test_p1_montant_nul_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _payer(self.reservation, '0')
        self.assertEqual(contexte.exception.champ, 'montant')

    def test_p1_date_de_paiement_future_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _payer(self.reservation, date_paiement=timezone.now() + datetime.timedelta(hours=1))
        self.assertEqual(contexte.exception.champ, 'date_paiement')

    def test_p4_reservation_en_attente_dont_la_date_est_passee_rien_n_est_enregistre(self):
        echue = creer_reservation(self.client_hygie, date=dans(-1))
        with self.assertRaises(ErreurMetier):
            _payer(echue)
        echue.refresh_from_db()
        self.assertEqual(echue.statut, StatutReservation.EN_ATTENTE)
        self.assertFalse(Paiement.objects.exists())


class PaiementApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        self.admin = creer_administrateur(GROUPE_PAIEMENTS).utilisateur
        self.donnees = {'reservation': self.reservation.pk, 'montant': '5000', 'mode_paiement': 'orange_money'}

    def test_administrateur_habilite_enregistre_et_la_reservation_est_confirmee(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['statut_reservation'], StatutReservation.CONFIRMEE)

    def test_mode_de_paiement_hors_liste_refuse(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'mode_paiement': 'especes'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mode_paiement', reponse.data)

    def test_reservation_annulee_refusee_en_400(self):
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('reservation', reponse.data)

    def test_un_client_ne_peut_pas_declarer_un_paiement(self):
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)

    def test_un_administrateur_sans_capacite_et_un_agent_sont_refuses(self):
        for utilisateur in (creer_administrateur().utilisateur, creer_agent().utilisateur):
            self.client.force_authenticate(user=utilisateur)
            self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)

    def test_anonyme_refuse(self):
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_un_client_ne_voit_que_les_paiements_de_ses_reservations(self):
        mien = _payer(self.reservation)
        etranger = _payer(creer_reservation(creer_client(), date=dans(2)))
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.get(URL_LISTE)
        self.assertEqual([p['id_paiement'] for p in reponse.data['results']], [mien.pk])
        url_etranger = reverse('paiements:paiement-detail', args=[etranger.pk])
        self.assertEqual(self.client.get(url_etranger).status_code, status.HTTP_404_NOT_FOUND)

    def test_filtre_par_reservation(self):
        _payer(self.reservation)
        _payer(creer_reservation(self.client_hygie, date=dans(4)))
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.get(URL_LISTE, {'reservation': self.reservation.pk})
        self.assertEqual(reponse.data['count'], 1)
        self.assertEqual(
            self.client.get(URL_LISTE, {'reservation': 'abc'}).status_code, status.HTTP_400_BAD_REQUEST,
        )


class PaiementBackOfficeTests(APITestCase):
    """L'admin Django applique les mêmes règles que l'API."""

    def setUp(self):
        self.client.force_login(creer_superuser())
        self.url_ajout = reverse('admin:paiements_paiement_add')
        self.reservation = creer_reservation(creer_client(), date=dans(2))

    def _formulaire(self, **valeurs):
        maintenant = timezone.localtime()
        donnees = {
            'reservation': self.reservation.pk, 'montant': '3000', 'mode_paiement': 'mtn_money',
            'date_paiement_0': maintenant.strftime('%Y-%m-%d'),
            'date_paiement_1': (maintenant - datetime.timedelta(minutes=5)).strftime('%H:%M:%S'),
        }
        donnees.update(valeurs)
        return donnees

    def test_saisie_dans_l_admin_confirme_la_reservation(self):
        reponse = self.client.post(self.url_ajout, self._formulaire())
        self.assertEqual(reponse.status_code, 302)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.CONFIRMEE)

    def test_montant_negatif_refuse_dans_l_admin(self):
        reponse = self.client.post(self.url_ajout, self._formulaire(montant='-5'))
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Paiement.objects.exists())
