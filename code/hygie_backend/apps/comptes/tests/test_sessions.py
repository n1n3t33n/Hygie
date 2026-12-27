"""Changer de mot de passe ou désactiver un compte ferme ses sessions ouvertes (22/12/2026)."""
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.models.zone import Zone

MOT_DE_PASSE = 'MotDePasse#2026Solide'
NOUVEAU_MOT_DE_PASSE = 'AutreMotDePasse#2027Solide'


class FermetureDesSessionsTests(APITestCase):

    def setUp(self):
        cache.clear()  # compteur d'échecs de connexion (règle C4)
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        self.utilisateur = Utilisateur.objects.create_user(username='awa', password=MOT_DE_PASSE)
        self.profil = Client.objects.create(utilisateur=self.utilisateur, zone=zone)
        self.url_refresh = reverse('token_refresh')

    def _se_connecter(self, mot_de_passe=MOT_DE_PASSE):
        reponse = self.client.post(
            reverse('token_obtain_pair'), {'identifiant': 'awa', 'password': mot_de_passe},
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        return reponse.data['refresh']

    def _rafraichir(self, jeton):
        return self.client.post(self.url_refresh, {'refresh': jeton}).status_code

    def test_changer_de_mot_de_passe_ferme_les_autres_sessions(self):
        jeton_telephone = self._se_connecter()
        jeton_tablette = self._se_connecter()
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self.client.post(reverse('comptes:mot-de-passe'), {
            'ancien_mot_de_passe': MOT_DE_PASSE, 'nouveau_mot_de_passe': NOUVEAU_MOT_DE_PASSE,
        })
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=None)
        self.assertEqual(self._rafraichir(jeton_telephone), status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self._rafraichir(jeton_tablette), status.HTTP_401_UNAUTHORIZED)
        nouveau_jeton = self._se_connecter(NOUVEAU_MOT_DE_PASSE)
        self.assertEqual(self._rafraichir(nouveau_jeton), status.HTTP_200_OK)

    def test_desactiver_un_compte_ferme_ses_sessions(self):
        jeton = self._se_connecter()
        superuser = Utilisateur.objects.create_superuser(username='patron', password=MOT_DE_PASSE)
        self.client.force_authenticate(user=superuser)
        url = reverse('comptes:client-desactiver', args=[self.profil.pk])
        self.assertEqual(self.client.post(url, {'actif': False}).status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=None)
        self.assertEqual(self._rafraichir(jeton), status.HTTP_401_UNAUTHORIZED)

    def test_reactiver_un_compte_permet_de_se_reconnecter(self):
        superuser = Utilisateur.objects.create_superuser(username='patron', password=MOT_DE_PASSE)
        self.client.force_authenticate(user=superuser)
        url = reverse('comptes:client-desactiver', args=[self.profil.pk])
        self.client.post(url, {'actif': False})
        self.client.post(url, {'actif': True})
        self.client.force_authenticate(user=None)
        self.assertEqual(self._rafraichir(self._se_connecter()), status.HTTP_200_OK)
