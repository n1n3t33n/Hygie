"""API Abonnement : souscription, fin d'abonnement et question « confirmation_requise »."""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.reservations.models import Abonnement, StatutReservation

from .fabriques import (
    aujourd_hui, creer_abonnement, creer_administrateur, creer_agent, creer_client,
    creer_formule, creer_reservation, creer_type_vehicule, dans, GROUPE_ABONNEMENTS,
)

URL_LISTE = reverse('reservations:abonnement-list-create')


def url_detail(abonnement):
    return reverse('reservations:abonnement-detail', args=[abonnement.pk])


class SouscriptionApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.donnees = {
            'formule': creer_formule().pk, 'type_vehicule': creer_type_vehicule().pk,
            'date_debut': aujourd_hui().isoformat(),
        }

    def test_le_client_souscrit_pour_lui_meme_quel_que_soit_le_corps(self):
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'client': creer_client().pk})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['client'], self.client_hygie.pk)

    def test_date_de_debut_passee_refusee_en_400(self):
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'date_debut': dans(-1).isoformat()})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('date_debut', reponse.data)

    def test_administrateur_habilite_souscrit_pour_un_client_precise(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_ABONNEMENTS).utilisateur)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'client': self.client_hygie.pk})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['client'], self.client_hygie.pk)

    def test_administrateur_doit_preciser_le_client(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_ABONNEMENTS).utilisateur)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('client', reponse.data)

    def test_administrateur_sans_capacite_refuse(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'client': self.client_hygie.pk})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_agent_refuse(self):
        self.client.force_authenticate(user=creer_agent().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)


class FinAbonnementApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(self.client_hygie, debut=aujourd_hui(), fin=None)
        self.client.force_authenticate(user=self.client_hygie.utilisateur)

    def test_seule_la_date_de_fin_est_modifiable(self):
        reponse = self.client.patch(
            url_detail(self.abonnement), {'date_fin': dans(5).isoformat(), 'formule': 1},
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('formule', reponse.data)

    def test_suppression_inexistante(self):
        reponse = self.client.delete(url_detail(self.abonnement))
        self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_l_abonnement_d_un_autre_client_repond_404(self):
        etranger = creer_abonnement(creer_client(), debut=aujourd_hui())
        self.assertEqual(self.client.get(url_detail(etranger)).status_code, status.HTTP_404_NOT_FOUND)

    def test_raccourcir_pose_la_question_puis_applique_la_reponse_oui(self):
        reservation = creer_reservation(self.client_hygie, date=dans(5), abonnement=self.abonnement)
        url, fin = url_detail(self.abonnement), dans(3).isoformat()

        question = self.client.patch(url, {'date_fin': fin}, format='json')
        self.assertEqual(question.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(question.data['code'], 'confirmation_requise')
        self.assertEqual(question.data['champ_reponse'], 'annuler_reservations')
        self.assertEqual(question.data['reservations'][0]['id_reservation'], reservation.pk)

        reponse = self.client.patch(url, {'date_fin': fin, 'annuler_reservations': True}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertNotIn('annuler_reservations', reponse.data)
        reservation.refresh_from_db()
        self.assertEqual(reservation.statut, StatutReservation.ANNULEE)

    def test_raccourcir_avec_la_reponse_non_refuse_en_400(self):
        creer_reservation(self.client_hygie, date=dans(5), abonnement=self.abonnement)
        reponse = self.client.patch(
            url_detail(self.abonnement),
            {'date_fin': dans(3).isoformat(), 'annuler_reservations': False}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIsNone(Abonnement.objects.get(pk=self.abonnement.pk).date_fin)
