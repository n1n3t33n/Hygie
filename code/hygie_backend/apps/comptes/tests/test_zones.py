from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.administrateur import Administrateur
from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.models.zone import Zone

MOT_DE_PASSE = 'MotDePasse#2026Solide'


class ZoneTests(APITestCase):
    """API Zone (Réf. 65) : lecture publique, écriture réservée aux administrateurs habilités."""

    def setUp(self):
        self.url_liste = reverse('comptes:zone-list-create')
        self.zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        self.url_detail = reverse('comptes:zone-detail', args=[self.zone.pk])
        self.superuser = Utilisateur.objects.create_superuser(
            username='patron', password=MOT_DE_PASSE
        )
        self.payload = {'nom': 'Marcory', 'type_zone': 'compound_ferme'}

    def _creer_client_avec_zone(self, zone, username='client_zone'):
        utilisateur = Utilisateur.objects.create_user(username=username, password=MOT_DE_PASSE)
        return Client.objects.create(
            utilisateur=utilisateur, telephone='+2250700000009', zone=zone
        )

    def test_liste_accessible_sans_connexion_et_triee_par_nom(self):
        Zone.objects.create(nom='Abobo', type_zone='quartier_ouvert')
        reponse = self.client.get(self.url_liste)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([z['nom'] for z in reponse.data], ['Abobo', 'Cocody'])

    def test_detail_accessible_sans_connexion(self):
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['nom'], 'Cocody')

    def test_inscription_client_avec_zone_issue_de_la_liste(self):
        id_zone = self.client.get(self.url_liste).data[0]['id_zone']
        reponse = self.client.post(reverse('comptes:client-inscription'), {
            'username': 'nouveau_client', 'password': MOT_DE_PASSE, 'nom': 'Kouassi',
            'prenom': 'Awa', 'telephone': '+2250700000000', 'zone': id_zone,
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)

    def test_creation_par_superuser_reussie(self):
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.post(self.url_liste, self.payload)
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Zone.objects.filter(nom='Marcory').exists())

    def test_creation_refusee_pour_un_client(self):
        client = self._creer_client_avec_zone(self.zone)
        self.client.force_authenticate(user=client.utilisateur)
        reponse = self.client.post(self.url_liste, self.payload)
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_creation_refusee_sans_connexion(self):
        reponse = self.client.post(self.url_liste, self.payload)
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_administrateur_du_groupe_gerer_zones_peut_modifier(self):
        utilisateur = Utilisateur.objects.create_user(username='admin_zones', password=MOT_DE_PASSE)
        Administrateur.objects.create(utilisateur=utilisateur)
        utilisateur.groups.add(Group.objects.get(name='Administrateur - Gérer les zones'))
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url_detail, {'nom': 'Cocody Angré'})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.zone.refresh_from_db()
        self.assertEqual(self.zone.nom, 'Cocody Angré')

    def test_modification_refusee_pour_un_agent_sans_permission(self):
        utilisateur = Utilisateur.objects.create_user(username='simple', password=MOT_DE_PASSE)
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url_detail, {'nom': 'Pirate'})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_suppression_refusee_si_des_clients_sont_rattaches(self):
        self._creer_client_avec_zone(self.zone)
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.delete(self.url_detail)
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('client', reponse.data['detail'].lower())
        self.assertTrue(Zone.objects.filter(pk=self.zone.pk).exists())

    def test_suppression_reussie_sans_client_rattache(self):
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.delete(self.url_detail)
        self.assertEqual(reponse.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Zone.objects.filter(pk=self.zone.pk).exists())
