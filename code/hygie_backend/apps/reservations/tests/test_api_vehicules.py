"""API Véhicule : décision V3 (Client CRUD sur les siens, Administrateur habilité en lecture)."""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.reservations.models import Vehicule

from .fabriques import (
    creer_administrateur, creer_agent, creer_client, creer_reservation, creer_type_vehicule,
    creer_vehicule, GROUPE_VEHICULES,
)

URL_LISTE = reverse('reservations:vehicule-list-create')


def url_detail(vehicule):
    return reverse('reservations:vehicule-detail', args=[vehicule.pk])


class VehiculeClientApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.client.force_authenticate(user=self.client_hygie.utilisateur)

    def test_anonyme_refuse(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_ajout_normalise_et_rattache_au_client_connecte(self):
        autre = creer_client()
        reponse = self.client.post(URL_LISTE, {
            'immatriculation': 'ab 1234 ci', 'type_vehicule': creer_type_vehicule().pk,
            'client': autre.pk,
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['immatriculation'], 'AB1234CI')
        self.assertEqual(reponse.data['client'], self.client_hygie.pk)

    def test_doublon_refuse_en_400_sur_l_immatriculation(self):
        creer_vehicule(self.client_hygie, immatriculation='AB1234CI')
        reponse = self.client.post(URL_LISTE, {
            'immatriculation': 'AB 1234 CI', 'type_vehicule': creer_type_vehicule().pk,
        })
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('immatriculation', reponse.data)

    def test_la_liste_ne_contient_que_ses_vehicules(self):
        mien = creer_vehicule(self.client_hygie)
        creer_vehicule(creer_client())
        reponse = self.client.get(URL_LISTE)
        self.assertEqual([v['id_vehicule'] for v in reponse.data], [mien.pk])

    def test_le_vehicule_d_un_autre_client_repond_404(self):
        etranger = creer_vehicule(creer_client())
        self.assertEqual(self.client.get(url_detail(etranger)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(url_detail(etranger)).status_code, status.HTTP_404_NOT_FOUND)

    def test_modification_partielle(self):
        vehicule = creer_vehicule(self.client_hygie)
        utilitaire = creer_type_vehicule('Utilitaire')
        reponse = self.client.patch(url_detail(vehicule), {'type_vehicule': utilitaire.pk})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['type_vehicule'], utilitaire.pk)
        self.assertEqual(reponse.data['type_vehicule_nom'], 'Utilitaire')

    def test_suppression_sans_reservation(self):
        vehicule = creer_vehicule(self.client_hygie)
        self.assertEqual(self.client.delete(url_detail(vehicule)).status_code, status.HTTP_204_NO_CONTENT)

    def test_suppression_refusee_en_409_si_reserve(self):
        vehicule = creer_vehicule(self.client_hygie)
        creer_reservation(self.client_hygie, vehicule=vehicule)
        reponse = self.client.delete(url_detail(vehicule))
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Vehicule.objects.filter(pk=vehicule.pk).exists())


class VehiculeAutresRolesApiTests(APITestCase):

    def setUp(self):
        self.vehicule = creer_vehicule(creer_client())

    def test_administrateur_habilite_lit_tous_les_vehicules(self):
        admin = creer_administrateur(GROUPE_VEHICULES)
        self.client.force_authenticate(user=admin.utilisateur)
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reponse.data), 1)
        self.assertEqual(self.client.get(url_detail(self.vehicule)).status_code, status.HTTP_200_OK)

    def test_administrateur_habilite_ne_peut_rien_modifier(self):
        admin = creer_administrateur(GROUPE_VEHICULES)
        self.client.force_authenticate(user=admin.utilisateur)
        reponse = self.client.patch(
            url_detail(self.vehicule), {'type_vehicule': creer_type_vehicule().pk},
        )
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_administrateur_sans_capacite_refuse(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)

    def test_agent_refuse(self):
        self.client.force_authenticate(user=creer_agent().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)
