from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models import Utilisateur
from apps.notifications.models import AppareilNotification, Notification
from apps.notifications.services.appareils import MAX_APPAREILS_PAR_UTILISATEUR

from .fabriques import (
    MOT_DE_PASSE, creer_administrateur, creer_agent, creer_appareil, creer_client,
    creer_notification,
)

URL_LISTE = reverse('notifications:notification-list')
URL_TOUT_LIRE = reverse('notifications:notification-tout-lire')
URL_NON_LUES = reverse('notifications:notification-non-lues')
URL_APPAREILS = reverse('notifications:appareil-enregistrer')


def url_lire(pk):
    return reverse('notifications:notification-lire', args=[pk])


def url_appareil(jeton):
    return reverse('notifications:appareil-retirer', args=[jeton])


class AccesTests(APITestCase):

    def test_connexion_obligatoire(self):
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_compte_sans_profil_refuse(self):
        sans_profil = Utilisateur.objects.create_user(username='orphelin', password=MOT_DE_PASSE)
        self.client.force_authenticate(user=sans_profil)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)

    def test_tous_les_roles_ont_acces(self):
        for utilisateur in (creer_client(), creer_agent(), creer_administrateur()):
            self.client.force_authenticate(user=utilisateur)
            self.assertEqual(self.client.get(URL_NON_LUES).status_code, status.HTTP_200_OK)


class ListeEtLectureTests(APITestCase):

    def setUp(self):
        self.moi = creer_client()
        self.autre = creer_agent()
        self.lue = creer_notification(self.moi, lue_le=timezone.now())
        self.non_lue = creer_notification(self.moi)
        self.chez_autre = creer_notification(self.autre)
        self.client.force_authenticate(user=self.moi)

    def test_liste_paginee_de_mes_notifications_seulement(self):
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['count'], 2)
        self.assertEqual([n['id'] for n in reponse.data['results']], [self.non_lue.pk, self.lue.pk])
        premiere = reponse.data['results'][0]
        self.assertEqual(premiere['type'], 'reservation_confirmee')
        self.assertEqual(premiere['donnees'], {'reservation_id': 1})
        self.assertFalse(premiere['lue'])

    def test_filtre_non_lues(self):
        reponse = self.client.get(URL_LISTE, {'non_lues': 'true'})
        self.assertEqual([n['id'] for n in reponse.data['results']], [self.non_lue.pk])
        self.assertEqual(self.client.get(URL_LISTE, {'non_lues': 'false'}).data['count'], 2)

    def test_filtre_invalide_refuse_en_400(self):
        reponse = self.client.get(URL_LISTE, {'non_lues': 'peut-etre'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('non_lues', reponse.data)

    def test_compteur_des_non_lues(self):
        self.assertEqual(self.client.get(URL_NON_LUES).data, {'nombre': 1})

    def test_lire_une_notification(self):
        reponse = self.client.post(url_lire(self.non_lue.pk))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertTrue(reponse.data['lue'])
        self.non_lue.refresh_from_db()
        self.assertIsNotNone(self.non_lue.lue_le)

    def test_la_notification_d_un_autre_repond_404(self):
        self.assertEqual(self.client.post(url_lire(self.chez_autre.pk)).status_code, status.HTTP_404_NOT_FOUND)
        self.chez_autre.refresh_from_db()
        self.assertIsNone(self.chez_autre.lue_le)

    def test_tout_lire(self):
        reponse = self.client.post(URL_TOUT_LIRE)
        self.assertEqual(reponse.data, {'nombre': 1})
        self.assertEqual(self.client.get(URL_NON_LUES).data, {'nombre': 0})
        self.assertFalse(Notification.objects.get(pk=self.chez_autre.pk).lue)

    def test_aucune_ecriture_directe(self):
        self.assertEqual(self.client.post(URL_LISTE, {}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class AppareilsTests(APITestCase):

    def setUp(self):
        self.moi = creer_client()
        self.client.force_authenticate(user=self.moi)

    def _enregistrer(self, jeton='jeton-fcm-1', plateforme='android'):
        return self.client.post(URL_APPAREILS, {'jeton': jeton, 'plateforme': plateforme}, format='json')

    def test_enregistrer_puis_reenregistrer(self):
        reponse = self._enregistrer()
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['plateforme'], 'android')
        reponse = self._enregistrer(plateforme='ios')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        appareil = AppareilNotification.objects.get()
        self.assertEqual((appareil.utilisateur, appareil.plateforme), (self.moi, 'ios'))

    def test_le_jeton_d_un_autre_compte_passe_au_compte_courant(self):
        ancien = creer_agent()
        creer_appareil(ancien, 'jeton-partage')
        self.assertEqual(self._enregistrer('jeton-partage').status_code, status.HTTP_200_OK)
        self.assertEqual(AppareilNotification.objects.get(jeton='jeton-partage').utilisateur, self.moi)

    def test_jeton_vide_ou_plateforme_inconnue_refuses(self):
        self.assertIn('jeton', self._enregistrer('   ').data)
        self.assertIn('plateforme', self._enregistrer(plateforme='windows').data)
        self.assertFalse(AppareilNotification.objects.exists())

    def test_nombre_d_appareils_limite(self):
        for numero in range(MAX_APPAREILS_PAR_UTILISATEUR + 2):
            self._enregistrer(f'jeton-{numero}')
        jetons = set(AppareilNotification.objects.filter(utilisateur=self.moi).values_list('jeton', flat=True))
        self.assertEqual(len(jetons), MAX_APPAREILS_PAR_UTILISATEUR)
        self.assertNotIn('jeton-0', jetons)
        self.assertIn(f'jeton-{MAX_APPAREILS_PAR_UTILISATEUR + 1}', jetons)

    def test_retirer_mon_appareil(self):
        creer_appareil(self.moi, 'jeton:avec-deux_points')
        reponse = self.client.delete(url_appareil('jeton:avec-deux_points'))
        self.assertEqual(reponse.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(AppareilNotification.objects.exists())

    def test_retirer_l_appareil_d_un_autre_repond_404(self):
        creer_appareil(creer_agent(), 'jeton-autre')
        self.assertEqual(self.client.delete(url_appareil('jeton-autre')).status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(AppareilNotification.objects.filter(jeton='jeton-autre').exists())


class AdminTests(APITestCase):
    """Le back-office des deux modèles s'affiche (lecture seule)."""

    def test_pages_d_administration(self):
        superuser = Utilisateur.objects.create_superuser(
            username='racine', password=MOT_DE_PASSE, email='racine@exemple.ci',
        )
        notification = creer_notification(superuser)
        creer_appareil(superuser)
        self.client.force_login(superuser)
        for nom in ('notification', 'appareilnotification'):
            url = reverse(f'admin:notifications_{nom}_changelist')
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        url = reverse('admin:notifications_notification_change', args=[notification.pk])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
