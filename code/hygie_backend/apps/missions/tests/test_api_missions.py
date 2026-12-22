"""API Missions (Réf. 37 à 40) : tournées, missions, exécution et réservations à planifier."""
import datetime

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.missions.models import Mission, Tournee
from apps.reservations.models import StatutReservation

from .fabriques import (
    GROUPE_MISSIONS, GROUPE_RESERVATIONS, StockageTemporaireMixin, aujourd_hui,
    creer_administrateur, creer_agent, creer_chef, creer_client, creer_mission, creer_png,
    creer_png_lourd, creer_reservation, creer_superuser, creer_tournee, creer_vehicule, dans,
    reservation_confirmee,
)

URL_TOURNEES = reverse('missions:tournee-list-create')
URL_MISSIONS = reverse('missions:mission-list-create')
URL_A_PLANIFIER = reverse('missions:reservations-a-planifier')


def url_mission(mission, action=None):
    if action is None:
        return reverse('missions:mission-detail', args=[mission.pk])
    return reverse(f'missions:mission-{action}', args=[mission.pk])


class TourneesApiTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.autre_chef = creer_chef()
        self.tournee = creer_tournee(self.chef)
        self.tournee_autre = creer_tournee(self.autre_chef)

    def test_anonyme_refuse_en_401(self):
        self.assertEqual(self.client.get(URL_TOURNEES).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(URL_TOURNEES, {}).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_m1_le_chef_cree_sa_tournee_et_le_createur_n_est_pas_lu_dans_le_corps(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        reponse = self.client.post(URL_TOURNEES, {
            'date_tournee': dans(3).isoformat(), 'createur': self.autre_chef.pk,
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['createur'], self.chef.pk)

    def test_m1_date_passee_refusee_en_400_sur_la_date(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        reponse = self.client.post(URL_TOURNEES, {'date_tournee': dans(-1).isoformat()})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('date_tournee', reponse.data)

    def test_m1_date_absente_refusee_en_400(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        reponse = self.client.post(URL_TOURNEES, {})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_m1_agent_client_et_admin_ne_creent_pas_de_tournee(self):
        donnees = {'date_tournee': dans(3).isoformat()}
        for utilisateur in (
            creer_agent().utilisateur, creer_client().utilisateur,
            creer_administrateur(GROUPE_MISSIONS).utilisateur, creer_superuser(),
        ):
            self.client.force_authenticate(user=utilisateur)
            reponse = self.client.post(URL_TOURNEES, donnees)
            self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Tournee.objects.count(), 2)

    def test_le_chef_ne_liste_que_ses_tournees(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        reponse = self.client.get(URL_TOURNEES)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([t['id_tournee'] for t in reponse.data['results']], [self.tournee.pk])

    def test_l_administrateur_habilite_liste_toutes_les_tournees(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_MISSIONS).utilisateur)
        self.assertEqual(self.client.get(URL_TOURNEES).data['count'], 2)

    def test_l_administrateur_sans_groupe_est_refuse(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        self.assertEqual(self.client.get(URL_TOURNEES).status_code, status.HTTP_403_FORBIDDEN)

    def test_agent_et_client_refuses_en_lecture(self):
        for utilisateur in (creer_agent().utilisateur, creer_client().utilisateur):
            self.client.force_authenticate(user=utilisateur)
            self.assertEqual(self.client.get(URL_TOURNEES).status_code, status.HTTP_403_FORBIDDEN)

    def test_detail_de_sa_tournee_et_404_sur_celle_d_un_autre_chef(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        url = reverse('missions:tournee-detail', args=[self.tournee.pk])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        url_autre = reverse('missions:tournee-detail', args=[self.tournee_autre.pk])
        self.assertEqual(self.client.get(url_autre).status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_visible_par_l_administrateur_habilite(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_MISSIONS).utilisateur)
        url = reverse('missions:tournee-detail', args=[self.tournee_autre.pk])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)


class CreationMissionApiTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.tournee = creer_tournee(self.chef, dans(2))
        self.reservation = reservation_confirmee(dans(2))
        self.agent = creer_agent()
        self.donnees = {
            'reservation': self.reservation.pk, 'tournee': self.tournee.pk,
            'agents': [self.agent.pk],
        }
        self.client.force_authenticate(user=self.chef.utilisateur)

    def test_m2_le_chef_cree_une_mission_planifiee(self):
        reponse = self.client.post(URL_MISSIONS, self.donnees, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['statut'], 'planifiee')
        self.assertEqual(reponse.data['agents'], [self.agent.pk])
        self.assertIsNone(reponse.data['photo_avant'])

    def test_rg8_la_tournee_d_un_autre_chef_est_refusee_en_400_sur_la_tournee(self):
        autre = creer_tournee(creer_chef(), dans(2))
        reponse = self.client.post(URL_MISSIONS, {**self.donnees, 'tournee': autre.pk}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_m2_reservation_en_attente_refusee_en_400_sur_la_reservation(self):
        en_attente = creer_reservation(creer_client(), date=dans(2))
        reponse = self.client.post(
            URL_MISSIONS, {**self.donnees, 'reservation': en_attente.pk}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('reservation', reponse.data)

    def test_m3_liste_d_agents_vide_refusee_en_400(self):
        reponse = self.client.post(URL_MISSIONS, {**self.donnees, 'agents': []}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('agents', reponse.data)

    def test_m3_agent_inexistant_refuse_en_400(self):
        reponse = self.client.post(URL_MISSIONS, {**self.donnees, 'agents': [999999]}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('agents', reponse.data)

    def test_m3_conflit_d_agent_refuse_en_400_sur_les_agents(self):
        self.client.post(URL_MISSIONS, self.donnees, format='json')
        autre = reservation_confirmee(dans(2))
        reponse = self.client.post(
            URL_MISSIONS, {**self.donnees, 'reservation': autre.pk}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('agents', reponse.data)

    def test_les_champs_en_lecture_seule_sont_ignores(self):
        reponse = self.client.post(
            URL_MISSIONS, {**self.donnees, 'demarree_le': '2026-01-01T00:00:00Z'}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(reponse.data['demarree_le'])

    def test_les_autres_roles_ne_creent_pas_de_mission(self):
        for utilisateur in (
            self.agent.utilisateur, creer_client().utilisateur,
            creer_administrateur(GROUPE_MISSIONS).utilisateur, creer_superuser(),
        ):
            self.client.force_authenticate(user=utilisateur)
            reponse = self.client.post(URL_MISSIONS, self.donnees, format='json')
            self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Mission.objects.exists())

    def test_anonyme_refuse_en_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.post(URL_MISSIONS, self.donnees, format='json').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class ConsultationMissionsApiTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.autre_chef = creer_chef()
        self.agent = creer_agent()
        self.agent_libre = creer_agent()
        self.client_hygie = creer_client()
        self.mission = creer_mission(
            creer_tournee(self.chef, dans(2)), [self.agent],
            reservation_confirmee(dans(2), client=self.client_hygie),
        )

    def _lister(self, utilisateur):
        self.client.force_authenticate(user=utilisateur)
        return self.client.get(URL_MISSIONS)

    def test_chaque_role_voit_ce_qui_le_concerne(self):
        for utilisateur, attendu in (
            (self.chef.utilisateur, 1), (self.agent.utilisateur, 1),
            (self.client_hygie.utilisateur, 1), (self.autre_chef.utilisateur, 0),
            (self.agent_libre.utilisateur, 0), (creer_client().utilisateur, 0),
            (creer_administrateur(GROUPE_MISSIONS).utilisateur, 1), (creer_superuser(), 1),
        ):
            reponse = self._lister(utilisateur)
            self.assertEqual(reponse.status_code, status.HTTP_200_OK)
            self.assertEqual(reponse.data['count'], attendu, utilisateur)

    def test_l_administrateur_sans_groupe_est_refuse(self):
        reponse = self._lister(creer_administrateur().utilisateur)
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonyme_refuse_en_401(self):
        self.assertEqual(self.client.get(URL_MISSIONS).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_champs_exposes(self):
        reponse = self._lister(self.chef.utilisateur)
        self.assertEqual(
            set(reponse.data['results'][0]),
            {'id_mission', 'reservation', 'tournee', 'agents', 'statut', 'detail_reservation', 'demarree_le',
             'terminee_le', 'photo_avant', 'photo_apres'},
        )

    def test_detail_404_sur_une_mission_non_visible(self):
        for utilisateur in (
            self.autre_chef.utilisateur, self.agent_libre.utilisateur, creer_client().utilisateur,
        ):
            self.client.force_authenticate(user=utilisateur)
            reponse = self.client.get(url_mission(self.mission))
            self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_visible_pour_agent_affecte_client_et_admin(self):
        for utilisateur in (
            self.agent.utilisateur, self.client_hygie.utilisateur,
            creer_administrateur(GROUPE_MISSIONS).utilisateur,
        ):
            self.client.force_authenticate(user=utilisateur)
            self.assertEqual(self.client.get(url_mission(self.mission)).status_code, 200)

    def test_le_client_est_en_lecture_seule(self):
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        reponse = self.client.patch(url_mission(self.mission), {'agents': [self.agent.pk]})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_put_et_delete_non_exposes(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        self.assertEqual(
            self.client.put(url_mission(self.mission), {}).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(url_mission(self.mission)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class ModificationAgentsApiTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.agent = creer_agent()
        self.nouveau = creer_agent()
        self.mission = creer_mission(creer_tournee(self.chef, dans(2)), [self.agent])

    def _patch(self, utilisateur, agents):
        self.client.force_authenticate(user=utilisateur)
        return self.client.patch(url_mission(self.mission), {'agents': agents}, format='json')

    def test_m4_le_chef_remplace_les_agents(self):
        reponse = self._patch(self.chef.utilisateur, [self.nouveau.pk])
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['agents'], [self.nouveau.pk])

    def test_m4_agents_obligatoires(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        reponse = self.client.patch(url_mission(self.mission), {}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('agents', reponse.data)

    def test_m4_liste_vide_refusee_en_400(self):
        reponse = self._patch(self.chef.utilisateur, [])
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_m4_mission_demarree_refusee_en_409(self):
        Mission.objects.filter(pk=self.mission.pk).update(
            demarree_le=datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc),
            photo_avant='missions/photos/avant.png',
        )
        reponse = self._patch(self.chef.utilisateur, [self.nouveau.pk])
        self.assertEqual(reponse.status_code, status.HTTP_409_CONFLICT)

    def test_rg8_un_autre_chef_ne_voit_pas_la_mission_404(self):
        reponse = self._patch(creer_chef().utilisateur, [self.nouveau.pk])
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_rg8_un_chef_affecte_mais_non_createur_est_refuse_en_403(self):
        autre_chef = creer_chef()
        self._patch(self.chef.utilisateur, [self.agent.pk, autre_chef.pk])
        reponse = self._patch(autre_chef.utilisateur, [self.nouveau.pk])
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_m4_agent_et_admin_refuses_en_403(self):
        for utilisateur in (
            self.agent.utilisateur, creer_administrateur(GROUPE_MISSIONS).utilisateur,
            creer_superuser(),
        ):
            reponse = self._patch(utilisateur, [self.nouveau.pk])
            self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_m3_conflit_refuse_en_400(self):
        occupe = creer_agent()
        creer_mission(creer_tournee(self.chef, dans(2)), [occupe], reservation_confirmee(dans(2)))
        reponse = self._patch(self.chef.utilisateur, [occupe.pk])
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('agents', reponse.data)

    def test_anonyme_refuse_en_401(self):
        reponse = self.client.patch(url_mission(self.mission), {'agents': []}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)


class ExecutionApiTests(StockageTemporaireMixin, APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.agent = creer_agent()
        self.reservation = reservation_confirmee(aujourd_hui())
        self.mission = creer_mission(
            creer_tournee(self.chef, aujourd_hui()), [self.agent], self.reservation,
        )

    def _poster(self, action, utilisateur, champ, fichier):
        self.client.force_authenticate(user=utilisateur)
        donnees = {champ: fichier} if fichier is not None else {}
        return self.client.post(url_mission(self.mission, action), donnees, format='multipart')

    def _demarrer(self, utilisateur=None, fichier='defaut'):
        fichier = creer_png() if fichier == 'defaut' else fichier
        return self._poster('demarrer', utilisateur or self.agent.utilisateur, 'photo_avant', fichier)

    def _terminer(self, utilisateur=None, fichier='defaut'):
        fichier = creer_png() if fichier == 'defaut' else fichier
        return self._poster('terminer', utilisateur or self.agent.utilisateur, 'photo_apres', fichier)

    def test_cycle_complet_demarrer_puis_terminer(self):
        reponse = self._demarrer()
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['statut'], 'en_cours')
        self.assertTrue(reponse.data['photo_avant'].startswith('http'))
        reponse = self._terminer()
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['statut'], 'terminee')
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.TERMINEE)

    def test_le_chef_de_la_tournee_peut_demarrer_et_terminer(self):
        self.assertEqual(self._demarrer(self.chef.utilisateur).status_code, 200)
        self.assertEqual(self._terminer(self.chef.utilisateur).status_code, 200)

    def test_photo_manquante_refusee_en_400_sur_le_champ(self):
        reponse = self._demarrer(fichier=None)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('photo_avant', reponse.data)

    def test_fichier_qui_n_est_pas_une_image_refuse_en_400(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        faux = SimpleUploadedFile('note.txt', b'pas une image', content_type='text/plain')
        reponse = self._demarrer(fichier=faux)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('photo_avant', reponse.data)

    def test_photo_de_plus_de_10_mo_refusee_en_400(self):
        from apps.missions.services.execution import TAILLE_MAX_PHOTO
        reponse = self._demarrer(fichier=creer_png_lourd(TAILLE_MAX_PHOTO + 1))
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('photo_avant', reponse.data)

    def test_rg7_terminer_une_mission_planifiee_refuse_en_409(self):
        self.assertEqual(self._terminer().status_code, status.HTTP_409_CONFLICT)

    def test_rg7_demarrer_deux_fois_refuse_en_409(self):
        self._demarrer()
        self.assertEqual(self._demarrer().status_code, status.HTTP_409_CONFLICT)

    def test_m5_reservation_annulee_refuse_le_demarrage_en_409(self):
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        self.assertEqual(self._demarrer().status_code, status.HTTP_409_CONFLICT)

    def test_m5_avant_le_jour_de_la_reservation_refuse_en_409(self):
        futur = reservation_confirmee(dans(3))
        self.mission = creer_mission(self.mission.tournee, [self.agent], futur)
        self.assertEqual(self._demarrer().status_code, status.HTTP_409_CONFLICT)

    def test_m6_reservation_annulee_pendant_la_mission_refuse_en_409_sans_rien_enregistrer(self):
        self._demarrer()
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        self.assertEqual(self._terminer().status_code, status.HTTP_409_CONFLICT)
        mission = Mission.objects.get(pk=self.mission.pk)
        self.assertIsNone(mission.terminee_le)
        self.assertFalse(mission.photo_apres)

    def test_agent_non_affecte_autre_chef_et_client_ne_voient_pas_la_mission_404(self):
        for utilisateur in (
            creer_agent().utilisateur, creer_chef().utilisateur,
        ):
            self.assertEqual(self._demarrer(utilisateur).status_code, status.HTTP_404_NOT_FOUND)

    def test_client_et_admin_refuses_en_403(self):
        for utilisateur in (
            self.reservation.client.utilisateur, creer_administrateur(GROUPE_MISSIONS).utilisateur,
            creer_superuser(),
        ):
            self.assertEqual(self._demarrer(utilisateur).status_code, status.HTTP_403_FORBIDDEN)

    def test_anonyme_refuse_en_401(self):
        self.client.force_authenticate(user=None)
        reponse = self.client.post(url_mission(self.mission, 'demarrer'), {}, format='multipart')
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_non_expose_sur_les_actions(self):
        self.client.force_authenticate(user=self.agent.utilisateur)
        reponse = self.client.get(url_mission(self.mission, 'demarrer'))
        self.assertEqual(reponse.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class ReservationsAPlanifierApiTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        client = creer_client()
        self.vehicule = creer_vehicule(client)
        self.reservation = reservation_confirmee(dans(2), client=client, vehicule=self.vehicule)
        reservation_confirmee(dans(3))
        creer_reservation(creer_client(), date=dans(2))

    def _lire(self, utilisateur, **parametres):
        self.client.force_authenticate(user=utilisateur)
        return self.client.get(URL_A_PLANIFIER, parametres)

    def test_le_chef_obtient_les_reservations_confirmees_de_la_date(self):
        reponse = self._lire(self.chef.utilisateur, date=dans(2).isoformat())
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reponse.data), 1)
        element = reponse.data[0]
        client = self.reservation.client
        self.assertEqual(element['id_reservation'], self.reservation.pk)
        self.assertEqual(element['creneau'], 'matin')
        self.assertEqual(element['client'], {'id': client.pk, 'nom': str(client)})
        self.assertEqual(element['zone'], {'id_zone': client.zone.pk, 'nom': client.zone.nom})
        self.assertEqual(element['vehicule']['id_vehicule'], self.vehicule.pk)

    def test_une_reservation_sans_vehicule_a_un_vehicule_nul(self):
        reponse = self._lire(self.chef.utilisateur, date=dans(3).isoformat())
        self.assertIsNone(reponse.data[0]['vehicule'])

    def test_une_reservation_deja_planifiee_disparait(self):
        creer_mission(creer_tournee(self.chef, dans(2)), [creer_agent()], self.reservation)
        reponse = self._lire(self.chef.utilisateur, date=dans(2).isoformat())
        self.assertEqual(reponse.data, [])

    def test_date_absente_ou_invalide_refusee_en_400(self):
        self.assertEqual(self._lire(self.chef.utilisateur).status_code, 400)
        self.assertEqual(self._lire(self.chef.utilisateur, date='demain').status_code, 400)
        reponse = self._lire(self.chef.utilisateur, date='2026-13-45')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('date', reponse.data)

    def test_administrateur_avec_view_reservation_autorise(self):
        admin = creer_administrateur(GROUPE_RESERVATIONS)
        self.assertEqual(self._lire(admin.utilisateur, date=dans(2).isoformat()).status_code, 200)
        self.assertEqual(self._lire(creer_superuser(), date=dans(2).isoformat()).status_code, 200)

    def test_administrateur_sans_view_reservation_refuse(self):
        admin = creer_administrateur(GROUPE_MISSIONS)
        self.assertEqual(self._lire(admin.utilisateur, date=dans(2).isoformat()).status_code, 403)

    def test_agent_et_client_refuses_en_403(self):
        for utilisateur in (creer_agent().utilisateur, creer_client().utilisateur):
            reponse = self._lire(utilisateur, date=dans(2).isoformat())
            self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonyme_refuse_en_401(self):
        reponse = self.client.get(URL_A_PLANIFIER, {'date': dans(2).isoformat()})
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)
