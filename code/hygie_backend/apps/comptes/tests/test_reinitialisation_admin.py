"""Réinitialisation du mot de passe par l'administrateur (décision du 22/12/2026)."""
import secrets

from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.administrateur import Administrateur
from apps.comptes.models.agent import Agent
from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.models.zone import Zone
from apps.comptes.services import mot_de_passe as service

# Mots de passe de test tirés au hasard à chaque lancement : aucun secret écrit en dur.
MOT_DE_PASSE = f'Ancien-{secrets.token_hex(8)}-A1'


class ReinitialisationAdminTests(APITestCase):

    def setUp(self):
        cache.clear()  # compteur d'échecs de connexion (règle C4)
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        self.superuser = Utilisateur.objects.create_superuser(username='patron', password=MOT_DE_PASSE)
        self.profil_patron = Administrateur.objects.get(utilisateur=self.superuser)  # créé par signal
        self.agent = Agent.objects.create(
            utilisateur=Utilisateur.objects.create_user(username='kofi', password=MOT_DE_PASSE),
            role='agent_laveur',
        )
        self.client_profil = Client.objects.create(
            utilisateur=Utilisateur.objects.create_user(username='awa', password=MOT_DE_PASSE),
            zone=zone,
        )
        self.autre_admin = Administrateur.objects.create(
            utilisateur=Utilisateur.objects.create_user(username='fatou', password=MOT_DE_PASSE),
        )

    def _url(self, type_compte, profil):
        return reverse(f'comptes:{type_compte}-reinitialiser-mot-de-passe', kwargs={'pk': profil.pk})

    def _cas(self):
        return [('agent', self.agent), ('client', self.client_profil), ('administrateur', self.autre_admin)]

    def _connexion(self, username, mot_de_passe):
        return self.client.post('/api/auth/login/', {'identifiant': username, 'password': mot_de_passe})

    def test_reinitialisation_de_chaque_type_de_compte(self):
        self.client.force_authenticate(user=self.superuser)
        for type_compte, profil in self._cas():
            with self.subTest(type_compte):
                reponse = self.client.post(self._url(type_compte, profil))
                self.assertEqual(reponse.status_code, status.HTTP_200_OK)
                temporaire = reponse.data['mot_de_passe_temporaire']
                self.assertGreaterEqual(len(temporaire), 12)
                profil.utilisateur.refresh_from_db()
                self.assertTrue(profil.utilisateur.check_password(temporaire))
                self.assertFalse(profil.utilisateur.check_password(MOT_DE_PASSE))
                validate_password(temporaire, profil.utilisateur)

    def test_l_ancien_mot_de_passe_ne_marche_plus_et_le_temporaire_oui(self):
        self.client.force_authenticate(user=self.superuser)
        temporaire = self.client.post(self._url('agent', self.agent)).data['mot_de_passe_temporaire']
        self.client.force_authenticate(user=None)
        self.assertEqual(self._connexion('kofi', MOT_DE_PASSE).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self._connexion('kofi', temporaire).status_code, status.HTTP_200_OK)

    def test_sessions_du_compte_fermees(self):
        refresh = self._connexion('awa', MOT_DE_PASSE).data['refresh']
        self.client.force_authenticate(user=self.superuser)
        self.client.post(self._url('client', self.client_profil))
        self.client.force_authenticate(user=None)
        reponse = self.client.post(reverse('token_refresh'), {'refresh': refresh})
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_compte_inactif_autorise(self):
        self.client_profil.utilisateur.is_active = False
        self.client_profil.utilisateur.save()
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.post(self._url('client', self.client_profil))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)

    def test_propre_compte_refuse_en_409(self):
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.post(self._url('administrateur', self.profil_patron))
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.check_password(MOT_DE_PASSE))

    def test_sans_permission_403(self):
        sans_droit = Administrateur.objects.create(
            utilisateur=Utilisateur.objects.create_user(username='limite', password=MOT_DE_PASSE),
        )
        self.client.force_authenticate(user=sans_droit.utilisateur)
        for type_compte, profil in self._cas():
            with self.subTest(type_compte):
                reponse = self.client.post(self._url(type_compte, profil))
                self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_403(self):
        self.client.force_authenticate(user=self.client_profil.utilisateur)
        for type_compte, profil in self._cas():
            with self.subTest(type_compte):
                reponse = self.client.post(self._url(type_compte, profil))
                self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonyme_401(self):
        for type_compte, profil in self._cas():
            with self.subTest(type_compte):
                reponse = self.client.post(self._url(type_compte, profil))
                self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profil_inexistant_404(self):
        self.client.force_authenticate(user=self.superuser)
        url = reverse('comptes:agent-reinitialiser-mot-de-passe', kwargs={'pk': 99999})
        self.assertEqual(self.client.post(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_mots_de_passe_temporaires_robustes_et_differents(self):
        generes = {service.generer_mot_de_passe_temporaire(self.superuser) for _ in range(30)}
        self.assertEqual(len(generes), 30)
        for mot in generes:
            self.assertGreaterEqual(len(mot), 12)
            self.assertTrue(any(c.isdigit() for c in mot))
            self.assertTrue(any(c.isupper() for c in mot))
            self.assertTrue(any(c.islower() for c in mot))
