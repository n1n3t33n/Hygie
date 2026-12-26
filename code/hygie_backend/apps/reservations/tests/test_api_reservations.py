"""API Réservation : décision R2 (qui peut consulter, créer, annuler, confirmer, terminer)."""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.reservations.models import StatutReservation

from .fabriques import (
    aujourd_hui, creer_administrateur, creer_agent, creer_client, creer_reservation,
    creer_superuser, creer_type_vehicule, creer_vehicule, dans, GROUPE_RESERVATIONS,
)

URL_LISTE = reverse('reservations:reservation-list-create')


def url_action(reservation, action):
    return reverse(f'reservations:reservation-{action}', args=[reservation.pk])


class CreationReservationApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.donnees = {
            'date_reservation': dans(2).isoformat(), 'creneau': 'matin',
            'type_vehicule': creer_type_vehicule().pk,
        }

    def test_reservation_en_attente_au_nom_du_client_connecte(self):
        reponse = self.client.post(URL_LISTE, {
            **self.donnees, 'client': creer_client().pk, 'statut': 'confirmee',
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['client'], self.client_hygie.pk)
        self.assertEqual(reponse.data['statut'], StatutReservation.EN_ATTENTE)

    def test_rg6_meme_creneau_refuse_en_400_sur_creneau(self):
        self.client.post(URL_LISTE, self.donnees)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('creneau', reponse.data)

    def test_rg1_sans_point_d_eau_refuse_en_400(self):
        sans_eau = creer_client(point_eau=False)
        self.client.force_authenticate(user=sans_eau.utilisateur)
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('non_field_errors', reponse.data)

    def test_vehicule_d_un_autre_client_traite_comme_inexistant(self):
        etranger = creer_vehicule(creer_client())
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'vehicule': etranger.pk})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('vehicule', reponse.data)

    def test_meme_un_superuser_ne_peut_pas_reserver(self):
        self.client.force_authenticate(user=creer_superuser())
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)


class ConsultationReservationApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.en_attente = creer_reservation(self.client_hygie, date=dans(2))
        self.confirmee = creer_reservation(
            self.client_hygie, date=dans(3), statut=StatutReservation.CONFIRMEE,
        )
        self.etrangere = creer_reservation(creer_client(), date=dans(2))
        self.client.force_authenticate(user=self.client_hygie.utilisateur)

    def test_anonyme_refuse(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_liste_paginee_limitee_aux_siennes(self):
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.data['count'], 2)
        ids = {r['id_reservation'] for r in reponse.data['results']}
        self.assertEqual(ids, {self.en_attente.pk, self.confirmee.pk})

    def test_filtre_par_statut(self):
        reponse = self.client.get(URL_LISTE, {'statut': 'confirmee'})
        self.assertEqual([r['id_reservation'] for r in reponse.data['results']], [self.confirmee.pk])

    def test_filtre_par_statut_invalide_refuse(self):
        reponse = self.client.get(URL_LISTE, {'statut': 'inconnu'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_la_reservation_d_un_autre_client_repond_404(self):
        url = reverse('reservations:reservation-detail', args=[self.etrangere.pk])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_administrateur_habilite_voit_toutes_les_reservations(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_RESERVATIONS).utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).data['count'], 3)

    def test_administrateur_sans_capacite_et_agent_refuses(self):
        for utilisateur in (creer_administrateur().utilisateur, creer_agent().utilisateur):
            self.client.force_authenticate(user=utilisateur)
            self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)


class TransitionsReservationApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.admin = creer_administrateur(GROUPE_RESERVATIONS).utilisateur

    def test_client_annule_sa_reservation(self):
        reservation = creer_reservation(self.client_hygie, date=dans(2))
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.post(url_action(reservation, 'annuler'))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['motif_annulation'], 'client')

    def test_client_ne_peut_pas_annuler_le_jour_meme_409(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.assertEqual(
            self.client.post(url_action(reservation, 'annuler')).status_code, status.HTTP_409_CONFLICT,
        )

    def test_client_ne_peut_pas_confirmer(self):
        reservation = creer_reservation(self.client_hygie)
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.assertEqual(
            self.client.post(url_action(reservation, 'confirmer')).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_administrateur_habilite_confirme_puis_termine(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        self.client.force_authenticate(user=self.admin)
        confirmee = self.client.post(url_action(reservation, 'confirmer'))
        self.assertEqual(confirmee.data['statut'], StatutReservation.CONFIRMEE)
        terminee = self.client.post(url_action(reservation, 'terminer'))
        self.assertEqual(terminee.data['statut'], StatutReservation.TERMINEE)

    def test_terminer_avant_le_jour_prevu_409(self):
        reservation = creer_reservation(
            self.client_hygie, date=dans(2), statut=StatutReservation.CONFIRMEE,
        )
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(url_action(reservation, 'terminer'))
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('detail', reponse.data)

    def test_administrateur_annule_avec_motif_administrateur(self):
        reservation = creer_reservation(self.client_hygie, date=aujourd_hui())
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(url_action(reservation, 'annuler'))
        self.assertEqual(reponse.data['motif_annulation'], 'administrateur')

    def test_administrateur_sans_capacite_ne_peut_pas_confirmer(self):
        reservation = creer_reservation(self.client_hygie)
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        self.assertEqual(
            self.client.post(url_action(reservation, 'confirmer')).status_code,
            status.HTTP_403_FORBIDDEN,
        )
