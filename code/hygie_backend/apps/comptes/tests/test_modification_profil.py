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


class ModificationProfilTests(APITestCase):
    """PATCH /api/comptes/me/ : champs modifiables selon le rôle (décision du 22/12/2026)."""

    def setUp(self):
        self.url = reverse('comptes:profil-courant')
        self.zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        self.autre_zone = Zone.objects.create(nom='Marcory', type_zone='quartier_ouvert')

    def _utilisateur(self, username):
        return Utilisateur.objects.create_user(
            username=username, password=MOT_DE_PASSE, email=f'{username}@test.ci',
            first_name='Awa', last_name='Kouassi',
        )

    def _client(self):
        utilisateur = self._utilisateur('cl')
        utilisateur.telephone = '+2250700000001'
        utilisateur.save(update_fields=['telephone'])
        Client.objects.create(
            utilisateur=utilisateur, zone=self.zone,
            point_eau_disponible=False,
        )
        return utilisateur

    def _agent(self, role='agent_laveur'):
        utilisateur = self._utilisateur(f'ag_{role}')
        utilisateur.telephone = '+2250700000002'
        utilisateur.save(update_fields=['telephone'])
        Agent.objects.create(utilisateur=utilisateur, role=role)
        return utilisateur

    def _administrateur(self):
        utilisateur = self._utilisateur('adm')
        Administrateur.objects.create(utilisateur=utilisateur)
        utilisateur.groups.add(Group.objects.get(name='Administrateur - Gérer les zones'))
        return utilisateur

    def test_refuse_sans_connexion(self):
        reponse = self.client.patch(self.url, {'nom': 'X'})
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_put_est_refuse_en_405(self):
        self.client.force_authenticate(user=self._client())
        self.assertEqual(self.client.put(self.url, {'nom': 'X'}).status_code, 405)

    def test_get_reste_disponible(self):
        self.client.force_authenticate(user=self._client())
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_200_OK)

    def test_client_modifie_tous_ses_champs_et_recoit_le_profil_complet(self):
        utilisateur = self._client()
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url, {
            'email': 'nouveau@test.ci', 'nom': 'Traore', 'prenom': 'Mariam',
            'telephone': '+2250500000009', 'zone': self.autre_zone.pk,
            'point_eau_disponible': True,
        }, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['role'], 'client')
        self.assertEqual(reponse.data['username'], 'cl')
        self.assertEqual(reponse.data['email'], 'nouveau@test.ci')
        self.assertEqual(reponse.data['nom'], 'Traore')
        self.assertEqual(reponse.data['prenom'], 'Mariam')
        self.assertEqual(reponse.data['telephone'], '+2250500000009')
        self.assertEqual(reponse.data['zone'], self.autre_zone.pk)
        self.assertTrue(reponse.data['point_eau_disponible'])
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.last_name, 'Traore')
        self.assertEqual(Client.objects.get(pk=utilisateur.pk).zone_id, self.autre_zone.pk)

    def test_modification_partielle_laisse_le_reste_intact(self):
        utilisateur = self._client()
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url, {'prenom': 'Fatou'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['prenom'], 'Fatou')
        self.assertEqual(reponse.data['nom'], 'Kouassi')
        self.assertEqual(reponse.data['telephone'], '+2250700000001')

    def test_corps_vide_ne_change_rien(self):
        self.client.force_authenticate(user=self._client())
        reponse = self.client.patch(self.url, {}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['nom'], 'Kouassi')

    def test_agent_laveur_modifie_son_telephone(self):
        utilisateur = self._agent()
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(
            self.url, {'telephone': '+2250100000000', 'email': 'a@test.ci'}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['telephone'], '+2250100000000')
        self.assertEqual(reponse.data['role_agent'], 'agent_laveur')
        self.assertEqual(Utilisateur.objects.get(pk=utilisateur.pk).telephone, '+2250100000000')

    def test_chef_equipe_modifie_son_nom(self):
        self.client.force_authenticate(user=self._agent('chef_equipe'))
        reponse = self.client.patch(self.url, {'nom': 'Chef'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['role'], 'chef_equipe')
        self.assertEqual(reponse.data['nom'], 'Chef')

    def test_administrateur_modifie_email_nom_prenom(self):
        self.client.force_authenticate(user=self._administrateur())
        reponse = self.client.patch(
            self.url, {'email': 'adm2@test.ci', 'nom': 'Boss', 'prenom': 'Chef'}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['email'], 'adm2@test.ci')
        self.assertEqual(reponse.data['groupes'], ['Administrateur - Gérer les zones'])

    def test_administrateur_ne_peut_pas_envoyer_de_telephone(self):
        self.client.force_authenticate(user=self._administrateur())
        reponse = self.client.patch(self.url, {'telephone': '+22501'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('telephone', reponse.data)

    def test_compte_sans_profil_n_accepte_que_email_nom_prenom(self):
        self.client.force_authenticate(user=self._utilisateur('nu'))
        ok = self.client.patch(self.url, {'nom': 'Seul'}, format='json')
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        refus = self.client.patch(self.url, {'telephone': '1'}, format='json')
        self.assertEqual(refus.status_code, status.HTTP_400_BAD_REQUEST)

    def test_agent_ne_peut_pas_modifier_zone_ni_point_eau(self):
        self.client.force_authenticate(user=self._agent())
        for champ, valeur in (('zone', self.zone.pk), ('point_eau_disponible', True)):
            reponse = self.client.patch(self.url, {champ: valeur}, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST, champ)
            self.assertIn(champ, reponse.data)

    def test_champs_interdits_refuses_en_400_explicite(self):
        utilisateur = self._client()
        self.client.force_authenticate(user=utilisateur)
        for champ, valeur in (
            ('username', 'pirate'), ('role', 'administrateur'), ('is_active', False),
            ('is_staff', True), ('is_superuser', True), ('password', 'x'),
        ):
            reponse = self.client.patch(self.url, {champ: valeur}, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST, champ)
            self.assertIn('pas modifiable', str(reponse.data[champ][0]))
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.username, 'cl')
        self.assertTrue(utilisateur.is_active)
        self.assertFalse(utilisateur.is_staff)

    def test_champ_interdit_empeche_toute_modification(self):
        utilisateur = self._client()
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url, {'nom': 'Change', 'is_staff': True}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.last_name, 'Kouassi')

    def test_email_au_mauvais_format_refuse(self):
        self.client.force_authenticate(user=self._client())
        reponse = self.client.patch(self.url, {'email': 'pas-un-email'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', reponse.data)

    def test_telephone_vide_ou_blanc_refuse(self):
        self.client.force_authenticate(user=self._client())
        for valeur in ('', '   '):
            reponse = self.client.patch(self.url, {'telephone': valeur}, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('telephone', reponse.data)
        self.assertEqual(Client.objects.get().utilisateur.telephone, '+2250700000001')

    def test_zone_inexistante_refusee(self):
        self.client.force_authenticate(user=self._client())
        reponse = self.client.patch(self.url, {'zone': 99999}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('zone', reponse.data)

    def test_nom_vide_refuse(self):
        self.client.force_authenticate(user=self._client())
        reponse = self.client.patch(self.url, {'nom': ''}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)


class LieuMemoriseProfilTests(APITestCase):
    """Dernier lieu mémorisé du Client : lu et corrigé par /api/comptes/me/ (22/12/2026)."""

    def setUp(self):
        self.url = reverse('comptes:profil-courant')
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        utilisateur = Utilisateur.objects.create_user(
            username='cl_lieu', password=MOT_DE_PASSE, email='cl_lieu@test.ci',
        )
        self.profil = Client.objects.create(
            utilisateur=utilisateur, zone=zone,
            point_eau_disponible=True, repere='Villa 3',
        )
        self.client.force_authenticate(user=utilisateur)

    def test_get_expose_le_lieu_memorise(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.data['repere'], 'Villa 3')
        self.assertIsNone(reponse.data['latitude'])

    def test_patch_du_lieu(self):
        reponse = self.client.patch(self.url, {
            'repere': '  Résidence Ivoire ', 'latitude': '5.359951', 'longitude': '-3.996641',
        })
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['repere'], 'Résidence Ivoire')
        self.assertEqual(reponse.data['latitude'], '5.359951')
        self.profil.refresh_from_db()
        self.assertEqual(str(self.profil.longitude), '-3.996641')

    def test_coordonnees_incompletes_ou_hors_bornes_refusees(self):
        for donnees, champ in [
            ({'latitude': '5.3'}, 'longitude'),
            ({'latitude': '95', 'longitude': '0'}, 'latitude'),
        ]:
            with self.subTest(donnees=donnees):
                reponse = self.client.patch(self.url, donnees)
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(champ, reponse.data)

    def test_effacer_la_position(self):
        self.profil.latitude, self.profil.longitude = 5, -4
        self.profil.save()
        reponse = self.client.patch(
            self.url, {'latitude': None, 'longitude': None}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertIsNone(reponse.data['latitude'])

    def test_agent_ne_peut_pas_envoyer_de_lieu(self):
        utilisateur = Utilisateur.objects.create_user(username='ag_lieu', password=MOT_DE_PASSE)
        Agent.objects.create(utilisateur=utilisateur)
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.patch(self.url, {'repere': 'Ici'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('repere', reponse.data)
