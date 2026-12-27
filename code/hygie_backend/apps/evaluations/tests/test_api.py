"""API des avis (Réf. 43) et des signalements (Réf. 44) : rôles, visibilité, filtres, 405."""
from django.contrib import admin
from django.contrib.auth.models import Group
from django.test import RequestFactory
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.evaluations.models import Avis, Signalement
from apps.evaluations.tests.fabriques import (
    GROUPE_EVALUATIONS, creer_avis, creer_chef_equipe, creer_mission, creer_signalement,
    creer_tournee,
)
from apps.reservations.tests.fabriques import (
    creer_administrateur, creer_agent, creer_client, creer_superuser,
)

URL_AVIS = reverse('evaluations:avis-list-create')
URL_SIGNALEMENTS = reverse('evaluations:signalement-list-create')


def _detail_avis(avis):
    return reverse('evaluations:avis-detail', args=[avis.pk])


def _detail_signalement(signalement):
    return reverse('evaluations:signalement-detail', args=[signalement.pk])


class _BaseApi(APITestCase):

    def setUp(self):
        self.proprietaire = creer_client()
        self.autre_client = creer_client()
        self.agent = creer_agent()
        self.autre_agent = creer_agent()
        self.chef = creer_chef_equipe()
        self.autre_chef = creer_chef_equipe()
        self.admin_habilite = creer_administrateur(GROUPE_EVALUATIONS)
        self.admin_simple = creer_administrateur()
        self.mission = creer_mission(
            self.proprietaire, tournee=creer_tournee(self.chef), agents=[self.agent])

    def se_connecter(self, profil):
        self.client.force_authenticate(user=getattr(profil, 'utilisateur', profil))

    def identifiants(self, reponse):
        return [element['mission'] for element in reponse.data['results']]


class AvisApiTests(_BaseApi):

    def test_anonyme_refuse(self):
        self.assertEqual(self.client.get(URL_AVIS).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(URL_AVIS, {}).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_depot_par_le_client_proprietaire(self):
        self.se_connecter(self.proprietaire)
        reponse = self.client.post(
            URL_AVIS, {'mission': self.mission.pk, 'note': 5, 'commentaire': 'Top'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED, reponse.data)
        self.assertEqual(reponse.data['note'], 5)
        self.assertTrue(Avis.objects.filter(mission=self.mission).exists())

    def test_depot_sans_commentaire(self):
        self.se_connecter(self.proprietaire)
        reponse = self.client.post(URL_AVIS, {'mission': self.mission.pk, 'note': 3}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)

    def test_depot_interdit_aux_autres_roles(self):
        for profil in (self.agent, self.chef, self.admin_habilite, creer_superuser()):
            with self.subTest(profil=str(profil)):
                self.se_connecter(profil)
                reponse = self.client.post(
                    URL_AVIS, {'mission': self.mission.pk, 'note': 4}, format='json')
                self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_depot_sur_la_mission_d_un_autre_client_donne_400_sur_mission(self):
        self.se_connecter(self.autre_client)
        reponse = self.client.post(URL_AVIS, {'mission': self.mission.pk, 'note': 4}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mission', reponse.data)

    def test_depot_mission_inexistante_ou_absente_donne_400(self):
        self.se_connecter(self.proprietaire)
        for corps in ({'mission': 999999, 'note': 4}, {'note': 4}, {'mission': 'abc', 'note': 4}):
            with self.subTest(corps=corps):
                reponse = self.client.post(URL_AVIS, corps, format='json')
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('mission', reponse.data)

    def test_note_invalide_donne_400_sur_note(self):
        self.se_connecter(self.proprietaire)
        for note in (0, 6, 'abc', None, 2.5):
            with self.subTest(note=note):
                reponse = self.client.post(
                    URL_AVIS, {'mission': self.mission.pk, 'note': note}, format='json')
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('note', reponse.data)

    def test_note_absente_donne_400(self):
        self.se_connecter(self.proprietaire)
        reponse = self.client.post(URL_AVIS, {'mission': self.mission.pk}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_mission_non_terminee_donne_409(self):
        en_cours = creer_mission(self.proprietaire, etat='en_cours')
        self.se_connecter(self.proprietaire)
        reponse = self.client.post(URL_AVIS, {'mission': en_cours.pk, 'note': 4}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)

    def test_second_avis_sur_la_meme_mission_donne_409(self):
        self.se_connecter(self.proprietaire)
        corps = {'mission': self.mission.pk, 'note': 4}
        self.client.post(URL_AVIS, corps, format='json')
        reponse = self.client.post(URL_AVIS, corps, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Avis.objects.count(), 1)

    def test_avis_non_supprimable_et_put_non_expose(self):
        avis = creer_avis(self.mission)
        for profil in (self.proprietaire, self.autre_client, self.agent, self.admin_habilite,
                       creer_superuser()):
            self.se_connecter(profil)
            for methode in ('put', 'delete'):
                with self.subTest(methode=methode, profil=str(profil)):
                    reponse = getattr(self.client, methode)(_detail_avis(avis), {'note': 1}, format='json')
                    self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(Avis.objects.get(pk=avis.pk).note, 4)

    def test_liste_du_client_limitee_a_ses_avis(self):
        creer_avis(self.mission)
        creer_avis(creer_mission(self.autre_client))
        self.se_connecter(self.proprietaire)
        self.assertEqual(self.identifiants(self.client.get(URL_AVIS)), [self.mission.pk])
        self.se_connecter(self.autre_client)
        self.assertEqual(len(self.client.get(URL_AVIS).data['results']), 1)

    def test_liste_agent_affecte_et_chef_createur(self):
        creer_avis(self.mission)
        creer_avis(creer_mission(self.autre_client))
        for profil in (self.agent, self.chef):
            self.se_connecter(profil)
            self.assertEqual(self.identifiants(self.client.get(URL_AVIS)), [self.mission.pk])
        for profil in (self.autre_agent, self.autre_chef):
            self.se_connecter(profil)
            self.assertEqual(self.client.get(URL_AVIS).data['count'], 0)

    def test_liste_administrateur_avec_et_sans_groupe(self):
        creer_avis(self.mission)
        creer_avis(creer_mission(self.autre_client))
        self.se_connecter(self.admin_habilite)
        self.assertEqual(self.client.get(URL_AVIS).data['count'], 2)
        self.se_connecter(creer_superuser())
        self.assertEqual(self.client.get(URL_AVIS).data['count'], 2)
        self.se_connecter(self.admin_simple)
        self.assertEqual(self.client.get(URL_AVIS).status_code, status.HTTP_403_FORBIDDEN)

    def test_detail_visible_et_non_visible(self):
        avis = creer_avis(self.mission)
        for profil in (self.proprietaire, self.agent, self.chef, self.admin_habilite):
            self.se_connecter(profil)
            self.assertEqual(self.client.get(_detail_avis(avis)).status_code, status.HTTP_200_OK)
        for profil in (self.autre_client, self.autre_agent, self.autre_chef):
            self.se_connecter(profil)
            self.assertEqual(self.client.get(_detail_avis(avis)).status_code, status.HTTP_404_NOT_FOUND)
        self.se_connecter(self.admin_simple)
        self.assertEqual(self.client.get(_detail_avis(avis)).status_code, status.HTTP_403_FORBIDDEN)

    def test_filtre_mission(self):
        autre = creer_mission(self.proprietaire)
        creer_avis(self.mission)
        creer_avis(autre)
        self.se_connecter(self.proprietaire)
        reponse = self.client.get(URL_AVIS, {'mission': autre.pk})
        self.assertEqual(self.identifiants(reponse), [autre.pk])

    def test_filtre_mission_non_numerique_donne_400(self):
        self.se_connecter(self.proprietaire)
        for valeur in ('abc', '-1', '1.5'):
            with self.subTest(valeur=valeur):
                reponse = self.client.get(URL_AVIS, {'mission': valeur})
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pagination_de_20(self):
        for _ in range(21):
            creer_avis(creer_mission(self.proprietaire))
        self.se_connecter(self.proprietaire)
        reponse = self.client.get(URL_AVIS)
        self.assertEqual((reponse.data['count'], len(reponse.data['results'])), (21, 20))
        self.assertEqual(len(self.client.get(URL_AVIS, {'page': 2}).data['results']), 1)


class SignalementsApiTests(_BaseApi):

    def setUp(self):
        super().setUp()
        self.mission = creer_mission(
            self.proprietaire, etat='en_cours', tournee=creer_tournee(self.chef), agents=[self.agent])

    def poster(self, mission=None, **corps):
        corps.setdefault('mission', (mission or self.mission).pk)
        corps.setdefault('description', 'Une rayure')
        return self.client.post(URL_SIGNALEMENTS, corps, format='json')

    def test_anonyme_refuse(self):
        self.assertEqual(self.client.get(URL_SIGNALEMENTS).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.poster().status_code, status.HTTP_401_UNAUTHORIZED)

    def test_type_deduit_de_l_auteur(self):
        attendus = ((self.proprietaire, 'client'), (self.agent, 'agent'), (self.chef, 'agent'))
        for profil, type_attendu in attendus:
            with self.subTest(type=type_attendu):
                self.se_connecter(profil)
                reponse = self.poster()
                self.assertEqual(reponse.status_code, status.HTTP_201_CREATED, reponse.data)
                self.assertEqual(reponse.data['type_signalement'], type_attendu)

    def test_le_type_envoye_dans_le_corps_est_ignore(self):
        self.se_connecter(self.proprietaire)
        reponse = self.poster(type_signalement='agent', type='agent')
        self.assertEqual(reponse.data['type_signalement'], 'client')

    def test_administrateur_ne_peut_pas_signaler(self):
        for profil in (self.admin_habilite, creer_superuser()):
            self.se_connecter(profil)
            self.assertEqual(self.poster().status_code, status.HTTP_403_FORBIDDEN)

    def test_mission_d_un_autre_traitee_comme_inexistante(self):
        for profil in (self.autre_client, self.autre_agent, self.autre_chef):
            with self.subTest(profil=profil.utilisateur.username):
                self.se_connecter(profil)
                reponse = self.poster()
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('mission', reponse.data)
        self.assertFalse(Signalement.objects.exists())

    def test_mission_planifiee_donne_409(self):
        planifiee = creer_mission(self.proprietaire, etat='planifiee')
        self.se_connecter(self.proprietaire)
        self.assertEqual(self.poster(planifiee).status_code, status.HTTP_409_CONFLICT)

    def test_mission_terminee_acceptee(self):
        terminee = creer_mission(self.proprietaire, etat='terminee')
        self.se_connecter(self.proprietaire)
        self.assertEqual(self.poster(terminee).status_code, status.HTTP_201_CREATED)

    def test_description_invalide_donne_400(self):
        self.se_connecter(self.proprietaire)
        for description in ('', '   ', 'a' * 2001, None):
            with self.subTest(description=description):
                reponse = self.poster(description=description)
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('description', reponse.data)

    def test_description_absente_donne_400(self):
        self.se_connecter(self.proprietaire)
        reponse = self.client.post(URL_SIGNALEMENTS, {'mission': self.mission.pk}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_signalement_non_modifiable_ni_supprimable(self):
        signalement = creer_signalement(self.mission)
        for profil in (self.proprietaire, self.agent, self.admin_habilite, creer_superuser()):
            self.se_connecter(profil)
            for methode in ('put', 'patch', 'delete'):
                with self.subTest(methode=methode, profil=str(profil)):
                    reponse = getattr(self.client, methode)(
                        _detail_signalement(signalement), {'description': 'x'}, format='json')
                    self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(Signalement.objects.get(pk=signalement.pk).description, 'Rayure sur la portière')

    def test_visibilite_des_listes(self):
        creer_signalement(self.mission)
        creer_signalement(creer_mission(self.autre_client, etat='en_cours'))
        visibles = (
            (self.proprietaire, 1), (self.agent, 1), (self.chef, 1), (self.admin_habilite, 2),
            (self.autre_agent, 0), (self.autre_chef, 0),
        )
        for profil, attendu in visibles:
            with self.subTest(profil=str(profil)):
                self.se_connecter(profil)
                self.assertEqual(self.client.get(URL_SIGNALEMENTS).data['count'], attendu)
        self.se_connecter(self.admin_simple)
        self.assertEqual(self.client.get(URL_SIGNALEMENTS).status_code, status.HTTP_403_FORBIDDEN)

    def test_detail_visible_et_non_visible(self):
        signalement = creer_signalement(self.mission)
        for profil in (self.proprietaire, self.agent, self.chef, self.admin_habilite):
            self.se_connecter(profil)
            self.assertEqual(
                self.client.get(_detail_signalement(signalement)).status_code, status.HTTP_200_OK)
        for profil in (self.autre_client, self.autre_agent, self.autre_chef):
            self.se_connecter(profil)
            self.assertEqual(
                self.client.get(_detail_signalement(signalement)).status_code, status.HTTP_404_NOT_FOUND)

    def test_filtres_mission_et_type(self):
        autre = creer_mission(self.proprietaire, etat='en_cours', agents=[self.agent])
        creer_signalement(self.mission, 'client')
        creer_signalement(autre, 'agent')
        self.se_connecter(self.admin_habilite)
        par_mission = self.client.get(URL_SIGNALEMENTS, {'mission': autre.pk})
        self.assertEqual(self.identifiants(par_mission), [autre.pk])
        par_type = self.client.get(URL_SIGNALEMENTS, {'type': 'client'})
        self.assertEqual(self.identifiants(par_type), [self.mission.pk])

    def test_filtres_invalides_donnent_400(self):
        self.se_connecter(self.admin_habilite)
        self.assertEqual(
            self.client.get(URL_SIGNALEMENTS, {'type': 'inconnu'}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            self.client.get(URL_SIGNALEMENTS, {'mission': 'x'}).status_code, status.HTTP_400_BAD_REQUEST)

    def test_pagination_de_20(self):
        for _ in range(21):
            creer_signalement(self.mission)
        self.se_connecter(self.proprietaire)
        reponse = self.client.get(URL_SIGNALEMENTS)
        self.assertEqual((reponse.data['count'], len(reponse.data['results'])), (21, 20))


class GroupeEtAdminTests(APITestCase):

    def test_le_groupe_consulter_les_evaluations_existe_avec_les_deux_lectures(self):
        groupe = Group.objects.get(name=GROUPE_EVALUATIONS)
        codes = set(groupe.permissions.values_list('codename', flat=True))
        self.assertEqual(codes, {'view_avis', 'view_signalement'})

    def test_le_groupe_moderer_les_avis_donne_lecture_et_modification_des_avis(self):
        groupe = Group.objects.get(name='Administrateur - Modérer les avis')
        codes = set(groupe.permissions.values_list('codename', flat=True))
        self.assertEqual(codes, {'view_avis', 'change_avis'})

    def test_back_office_en_lecture_seule(self):
        requete = RequestFactory().get('/')
        requete.user = creer_superuser()
        for modele in (Avis, Signalement):
            site = admin.site._registry[modele]
            with self.subTest(modele=modele.__name__):
                self.assertFalse(site.has_add_permission(requete))
                # Seul le masquage d'un avis est modifiable (décision du 22/12/2026, voir
                # test_api_moderation) ; les champs d'un avis restent en lecture seule.
                self.assertEqual(site.has_change_permission(requete), modele is Avis)
                self.assertFalse(site.has_delete_permission(requete))
                self.assertTrue(site.has_view_permission(requete))
