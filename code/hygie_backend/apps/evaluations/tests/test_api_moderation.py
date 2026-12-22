"""API : modification d'un avis (PATCH, 48 h) et modération (masquer / afficher)."""
from datetime import timedelta

from django.contrib import admin
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from apps.evaluations.models import Avis
from apps.evaluations.tests.fabriques import (
    GROUPE_EVALUATIONS, GROUPE_MODERATION, creer_avis, creer_mission,
)
from apps.evaluations.tests.test_api import URL_AVIS, _BaseApi, _detail_avis
from apps.reservations.tests.fabriques import creer_administrateur, creer_superuser


def _action(nom, avis):
    return reverse(f'evaluations:avis-{nom}', args=[avis.pk])


class ModificationAvisApiTests(_BaseApi):

    def setUp(self):
        super().setUp()
        self.avis = creer_avis(self.mission, note=3, commentaire='Moyen')

    def _patch(self, corps, profil=None):
        self.se_connecter(profil or self.proprietaire)
        return self.client.patch(_detail_avis(self.avis), corps, format='json')

    def test_anonyme_refuse(self):
        reponse = self.client.patch(_detail_avis(self.avis), {'note': 5}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_l_auteur_modifie_dans_le_delai(self):
        reponse = self._patch({'note': 5, 'commentaire': 'Finalement top'})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK, reponse.data)
        self.assertEqual((reponse.data['note'], reponse.data['commentaire']), (5, 'Finalement top'))
        self.assertIsNotNone(reponse.data['modifie_le'])
        self.assertFalse(reponse.data['masque'])
        self.assertNotIn('motif_masquage', reponse.data)

    def test_avis_jamais_modifie_a_modifie_le_nul(self):
        self.se_connecter(self.proprietaire)
        self.assertIsNone(self.client.get(_detail_avis(self.avis)).data['modifie_le'])

    def test_modification_partielle(self):
        reponse = self._patch({'commentaire': 'Nouveau'})
        self.assertEqual((reponse.data['note'], reponse.data['commentaire']), (3, 'Nouveau'))

    def test_modification_a_47_heures_acceptee_a_49_heures_refusee(self):
        Avis.objects.filter(pk=self.avis.pk).update(cree_le=timezone.now() - timedelta(hours=47))
        self.assertEqual(self._patch({'note': 4}).status_code, status.HTTP_200_OK)
        Avis.objects.filter(pk=self.avis.pk).update(cree_le=timezone.now() - timedelta(hours=49))
        reponse = self._patch({'note': 5})
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('48', str(reponse.data))
        self.assertEqual(Avis.objects.get(pk=self.avis.pk).note, 4)

    def test_un_autre_client_obtient_404(self):
        self.assertEqual(self._patch({'note': 5}, self.autre_client).status_code,
                         status.HTTP_404_NOT_FOUND)

    def test_agent_chef_et_administrateurs_obtiennent_403(self):
        moderateur = creer_administrateur(GROUPE_MODERATION)
        for profil in (self.agent, self.chef, self.admin_habilite, moderateur, creer_superuser()):
            with self.subTest(profil=str(profil)):
                self.assertEqual(self._patch({'note': 5}, profil).status_code,
                                 status.HTTP_403_FORBIDDEN)
        self.assertEqual(Avis.objects.get(pk=self.avis.pk).note, 3)

    def test_champs_interdits_donnent_400(self):
        for champ in ('mission', 'id_avis', 'cree_le', 'modifie_le', 'masque', 'auteur'):
            with self.subTest(champ=champ):
                reponse = self._patch({'note': 4, champ: 1})
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(champ, reponse.data)
        self.assertEqual(Avis.objects.get(pk=self.avis.pk).note, 3)

    def test_note_invalide_donne_400_sur_note(self):
        for note in (0, 6, 'abc', None, 2.5):
            with self.subTest(note=note):
                reponse = self._patch({'note': note})
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('note', reponse.data)

    def test_corps_vide_donne_409_avec_message(self):
        self.assertEqual(self._patch({}).status_code, status.HTTP_409_CONFLICT)

    def test_avis_masque_non_modifiable_par_son_auteur(self):
        self.avis.masque = True
        self.avis.save()
        self.assertEqual(self._patch({'note': 5}).status_code, status.HTTP_409_CONFLICT)

    def test_put_et_delete_donnent_405(self):
        self.se_connecter(self.proprietaire)
        for methode in ('put', 'delete'):
            reponse = getattr(self.client, methode)(_detail_avis(self.avis), {'note': 1}, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class ModerationAvisApiTests(_BaseApi):

    def setUp(self):
        super().setUp()
        self.moderateur = creer_administrateur(GROUPE_MODERATION)
        self.avis = creer_avis(self.mission)

    def _post(self, nom, profil, corps=None):
        self.se_connecter(profil)
        return self.client.post(_action(nom, self.avis), corps or {}, format='json')

    def test_anonyme_refuse(self):
        for nom in ('masquer', 'afficher'):
            reponse = self.client.post(_action(nom, self.avis), {}, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_le_moderateur_masque_avec_motif(self):
        reponse = self._post('masquer', self.moderateur, {'motif': 'Propos injurieux'})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK, reponse.data)
        self.assertTrue(reponse.data['masque'])
        self.assertEqual(reponse.data['motif_masquage'], 'Propos injurieux')
        self.assertIsNotNone(reponse.data['masque_le'])
        self.assertTrue(Avis.objects.get(pk=self.avis.pk).masque)

    def test_masquer_sans_corps_et_superuser(self):
        reponse = self._post('masquer', creer_superuser())
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['motif_masquage'], '')

    def test_motif_trop_long_donne_400(self):
        reponse = self._post('masquer', self.moderateur, {'motif': 'x' * 256})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('motif', reponse.data)
        self.assertFalse(Avis.objects.get(pk=self.avis.pk).masque)

    def test_afficher_reaffiche(self):
        self._post('masquer', self.moderateur, {'motif': 'A'})
        reponse = self._post('afficher', self.moderateur)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual((reponse.data['masque'], reponse.data['masque_le'],
                          reponse.data['motif_masquage']), (False, None, ''))

    def test_avis_inexistant_donne_404(self):
        self.se_connecter(self.moderateur)
        reponse = self.client.post(reverse('evaluations:avis-masquer', args=[999999]), {}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_les_autres_profils_obtiennent_403(self):
        for profil in (self.admin_habilite, self.admin_simple, self.proprietaire, self.agent, self.chef):
            for nom in ('masquer', 'afficher'):
                with self.subTest(profil=str(profil), action=nom):
                    self.assertEqual(self._post(nom, profil).status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Avis.objects.get(pk=self.avis.pk).masque)

    def test_get_sur_une_action_donne_405_pour_le_moderateur(self):
        self.se_connecter(self.moderateur)
        self.assertEqual(self.client.get(_action('masquer', self.avis)).status_code,
                         status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_le_groupe_moderation_donne_lecture_et_modification_le_groupe_consultation_non(self):
        self.assertTrue(self.moderateur.utilisateur.has_perm('evaluations.view_avis'))
        self.assertTrue(self.moderateur.utilisateur.has_perm('evaluations.change_avis'))
        self.assertFalse(self.admin_habilite.utilisateur.has_perm('evaluations.change_avis'))

    def test_visibilite_d_un_avis_masque_selon_le_role(self):
        self._post('masquer', self.moderateur, {'motif': 'Hors sujet'})
        # Administrateur : visible, avec le détail de la modération.
        for profil in (self.moderateur, self.admin_habilite):
            self.se_connecter(profil)
            donnees = self.client.get(_detail_avis(self.avis)).data
            self.assertTrue(donnees['masque'])
            self.assertEqual(donnees['motif_masquage'], 'Hors sujet')
            self.assertEqual(self.client.get(URL_AVIS).data['count'], 1)
        # Auteur : visible avec masque=true, sans le motif interne.
        self.se_connecter(self.proprietaire)
        donnees = self.client.get(_detail_avis(self.avis)).data
        self.assertTrue(donnees['masque'])
        self.assertNotIn('motif_masquage', donnees)
        self.assertEqual(self.client.get(URL_AVIS).data['count'], 1)
        # Agent affecté et chef : exclu du détail (404) et de la liste.
        for profil in (self.agent, self.chef):
            self.se_connecter(profil)
            self.assertEqual(self.client.get(_detail_avis(self.avis)).status_code,
                             status.HTTP_404_NOT_FOUND)
            self.assertEqual(self.client.get(URL_AVIS).data['count'], 0)

    def test_un_avis_reaffiche_redevient_visible_des_agents(self):
        self._post('masquer', self.moderateur)
        self._post('afficher', self.moderateur)
        self.se_connecter(self.agent)
        self.assertEqual(self.client.get(_detail_avis(self.avis)).status_code, status.HTTP_200_OK)

    def test_les_avis_non_masques_des_autres_missions_restent_visibles_des_agents(self):
        autre = creer_avis(creer_mission(self.autre_client, agents=[self.agent]))
        self._post('masquer', self.moderateur)
        self.se_connecter(self.agent)
        reponse = self.client.get(URL_AVIS)
        self.assertEqual([a['id_avis'] for a in reponse.data['results']], [autre.pk])


class AdminAvisTests(_BaseApi):

    def _admin(self):
        return admin.site._registry[Avis]

    def _requete(self, profil):
        requete = RequestFactory().get('/')
        requete.user = profil.utilisateur
        return requete

    def test_champs_en_lecture_seule_sauf_le_masquage(self):
        modeles = self._admin()
        modifiables = set(modeles.fields) - set(modeles.readonly_fields)
        self.assertEqual(modifiables, {'masque', 'motif_masquage'})

    def test_droits_selon_la_capacite(self):
        modeles = self._admin()
        moderateur = creer_administrateur(GROUPE_MODERATION)
        self.assertTrue(modeles.has_change_permission(self._requete(moderateur)))
        self.assertFalse(modeles.has_change_permission(self._requete(self.admin_habilite)))
        for profil in (moderateur, self.admin_habilite):
            self.assertFalse(modeles.has_add_permission(self._requete(profil)))
            self.assertFalse(modeles.has_delete_permission(self._requete(profil)))

    def test_enregistrement_passe_par_les_services(self):
        avis = creer_avis(self.mission)
        avis.masque = True
        avis.motif_masquage = 'Via admin'
        self._admin().save_model(None, avis, None, True)
        avis.refresh_from_db()
        self.assertIsNotNone(avis.masque_le)
        avis.masque = False
        self._admin().save_model(None, avis, None, True)
        avis.refresh_from_db()
        self.assertEqual((avis.masque, avis.masque_le, avis.motif_masquage), (False, None, ''))
