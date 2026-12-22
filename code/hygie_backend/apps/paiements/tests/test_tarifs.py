"""API Tarif (Réf. 31) : catalogue public, gestion par le groupe « Gérer les tarifs »."""
from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import Tarif
from apps.reservations.tests.fabriques import creer_administrateur, creer_client

GROUPE_TARIFS = 'Administrateur - Gérer les tarifs'
URL_LISTE = reverse('paiements:tarif-list-create')


def url_detail(tarif):
    return reverse('paiements:tarif-detail', args=[tarif.pk])


class CatalogueTarifsTests(APITestCase):

    def setUp(self):
        self.lavage = Tarif.objects.create(nom='Lavage complet', prix=Decimal('5000'))
        self.ancien = Tarif.objects.create(nom='Ancienne formule', prix=Decimal('3000'), actif=False)

    def test_un_visiteur_non_connecte_voit_les_tarifs_actifs(self):
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([t['id_tarif'] for t in reponse.data], [self.lavage.pk])

    def test_un_tarif_desactive_est_introuvable_pour_un_client(self):
        self.client.force_authenticate(user=creer_client().utilisateur)
        self.assertEqual(self.client.get(url_detail(self.ancien)).status_code, status.HTTP_404_NOT_FOUND)

    def test_un_administrateur_habilite_voit_aussi_les_tarifs_desactives(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        self.assertEqual(len(self.client.get(URL_LISTE).data), 2)


class GestionTarifsTests(APITestCase):

    def setUp(self):
        self.admin = creer_administrateur(GROUPE_TARIFS).utilisateur
        self.tarif = Tarif.objects.create(nom='Lavage express', prix=Decimal('2500'))

    def test_creation_par_un_administrateur_habilite(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, {'nom': 'Lavage SUV', 'prix': '7500'})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertTrue(reponse.data['actif'])

    def test_prix_nul_ou_negatif_refuse(self):
        self.client.force_authenticate(user=self.admin)
        for prix in ('0', '-100'):
            reponse = self.client.post(URL_LISTE, {'nom': 'Gratuit', 'prix': prix})
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('prix', reponse.data)

    def test_modification_et_desactivation(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.patch(url_detail(self.tarif), {'prix': '3000', 'actif': False})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.tarif.refresh_from_db()
        self.assertEqual(self.tarif.prix, Decimal('3000'))
        self.assertFalse(self.tarif.actif)

    def test_suppression_inexistante(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.delete(url_detail(self.tarif))
        self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_un_client_ne_peut_pas_creer_de_tarif(self):
        self.client.force_authenticate(user=creer_client().utilisateur)
        reponse = self.client.post(URL_LISTE, {'nom': 'Pirate', 'prix': '1'})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_un_administrateur_sans_capacite_ne_peut_pas_modifier(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        reponse = self.client.patch(url_detail(self.tarif), {'prix': '1'})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_un_visiteur_non_connecte_ne_peut_pas_creer(self):
        reponse = self.client.post(URL_LISTE, {'nom': 'Anonyme', 'prix': '1000'})
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)
