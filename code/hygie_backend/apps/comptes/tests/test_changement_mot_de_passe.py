from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.utilisateur import Utilisateur

ANCIEN = 'MotDePasse#2026Solide'
NOUVEAU = 'NouveauSecret#2027Fort'
URL_LOGIN = '/api/auth/login/'


class ChangementMotDePasseTests(APITestCase):
    """Changement de mot de passe de l'utilisateur connecté (Réf. 26)."""

    def setUp(self):
        cache.clear()  # compteur d'échecs de connexion (règle C4)
        self.url = reverse('comptes:mot-de-passe')
        self.utilisateur = Utilisateur.objects.create_user(username='awa', password=ANCIEN)

    def _changer(self, ancien=ANCIEN, nouveau=NOUVEAU):
        return self.client.post(self.url, {
            'ancien_mot_de_passe': ancien, 'nouveau_mot_de_passe': nouveau,
        })

    def _connexion(self, mot_de_passe):
        return self.client.post(URL_LOGIN, {'identifiant': 'awa', 'password': mot_de_passe})

    def test_changement_reussi_remplace_le_mot_de_passe(self):
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self._changer()
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertIn('detail', reponse.data)
        self.client.force_authenticate(user=None)
        self.assertEqual(self._connexion(ANCIEN).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self._connexion(NOUVEAU).status_code, status.HTTP_200_OK)

    def test_ancien_mot_de_passe_faux_refuse(self):
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self._changer(ancien='Faux#MotDePasse1')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('ancien_mot_de_passe', reponse.data)
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password(ANCIEN))

    def test_nouveau_mot_de_passe_trop_faible_refuse(self):
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self._changer(nouveau='123')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nouveau_mot_de_passe', reponse.data)

    def test_nouveau_identique_a_l_ancien_refuse(self):
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self._changer(nouveau=ANCIEN)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nouveau_mot_de_passe', reponse.data)

    def test_champs_manquants_refuses(self):
        self.client.force_authenticate(user=self.utilisateur)
        reponse = self.client.post(self.url, {})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_refuse_sans_connexion(self):
        self.assertEqual(self._changer().status_code, status.HTTP_401_UNAUTHORIZED)
