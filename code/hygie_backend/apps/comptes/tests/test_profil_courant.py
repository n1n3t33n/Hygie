from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.administrateur import Administrateur
from apps.comptes.models.agent import Agent
from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.models.zone import Zone

MOT_DE_PASSE = 'MotDePasse#2026Solide'


class ProfilCourantTests(APITestCase):
    """Profil de l'utilisateur connecté (Réf. 27) — lecture seule."""

    def setUp(self):
        self.url = reverse('comptes:profil-courant')

    def _utilisateur(self, username):
        return Utilisateur.objects.create_user(
            username=username, password=MOT_DE_PASSE, email=f'{username}@test.ci',
            first_name='Awa', last_name='Kouassi',
        )

    def test_refuse_sans_connexion(self):
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profil_client(self):
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        utilisateur = self._utilisateur('cl')
        utilisateur.telephone = '+2250700000001'
        utilisateur.save(update_fields=['telephone'])
        Client.objects.create(
            utilisateur=utilisateur, zone=zone,
            point_eau_disponible=True,
        )
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['role'], 'client')
        self.assertEqual(reponse.data['username'], 'cl')
        self.assertEqual(reponse.data['email'], 'cl@test.ci')
        self.assertEqual(reponse.data['nom'], 'Kouassi')
        self.assertEqual(reponse.data['prenom'], 'Awa')
        self.assertEqual(reponse.data['telephone'], '+2250700000001')
        self.assertEqual(reponse.data['zone'], zone.pk)
        self.assertTrue(reponse.data['point_eau_disponible'])

    def test_profil_agent(self):
        utilisateur = self._utilisateur('ag')
        utilisateur.telephone = '+2250700000002'
        utilisateur.save(update_fields=['telephone'])
        Agent.objects.create(utilisateur=utilisateur, role='agent_laveur')
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.data['role'], 'agent')
        self.assertEqual(reponse.data['telephone'], '+2250700000002')
        self.assertEqual(reponse.data['role_agent'], 'agent_laveur')
        self.assertNotIn('zone', reponse.data)

    def test_profil_chef_equipe(self):
        utilisateur = self._utilisateur('chef')
        Agent.objects.create(utilisateur=utilisateur, role='chef_equipe')
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.data['role'], 'chef_equipe')
        self.assertEqual(reponse.data['role_agent'], 'chef_equipe')

    def test_profil_administrateur_liste_ses_groupes(self):
        utilisateur = self._utilisateur('adm')
        Administrateur.objects.create(utilisateur=utilisateur)
        utilisateur.groups.add(Group.objects.get(name='Administrateur - Gérer les zones'))
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.data['role'], 'administrateur')
        self.assertEqual(reponse.data['groupes'], ['Administrateur - Gérer les zones'])

    def test_profil_sans_role(self):
        utilisateur = self._utilisateur('nu')
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertIsNone(reponse.data['role'])

    def test_ecriture_non_autorisee(self):
        utilisateur = self._utilisateur('ro')
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.post(self.url, {'username': 'x'})
        self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
