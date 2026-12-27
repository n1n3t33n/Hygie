"""
Messages en français et en anglais (Réf. 77, règles L1 à L3 de services/langues.py, N5 de
notifications/services/notifications.py).
"""
import pathlib
import re

from django.conf import settings
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext_lazy
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models import Utilisateur
from apps.notifications.models import Notification, TypeNotification
from apps.notifications.services.notifications import notifier
from apps.reservations.models import Creneau
from apps.reservations.services import notifications as notifications_reservations
from apps.reservations.tests.fabriques import (
    creer_client, creer_reservation, creer_superuser, creer_zone,
)

MOT_DE_PASSE = 'Hygie-Test-2026!'
URL_INSCRIPTION = reverse('comptes:client-inscription')
URL_PROFIL = reverse('comptes:profil-courant')
URL_STATISTIQUES = reverse('pilotage:statistiques')


class LangueDesReponsesTests(APITestCase):
    """L1 : Accept-Language choisit la langue des réponses ; français par défaut."""

    def setUp(self):
        self.client.force_authenticate(user=creer_client().utilisateur)

    def test_refus_de_permission_dans_la_langue_demandee(self):
        francais = self.client.get(URL_STATISTIQUES)
        anglais = self.client.get(URL_STATISTIQUES, HTTP_ACCEPT_LANGUAGE='en')
        self.assertEqual(francais.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            francais.data['detail'], "Vous n'avez pas le droit de consulter les statistiques.",
        )
        self.assertEqual(anglais.data['detail'], "You are not allowed to view the statistics.")

    def test_langue_non_proposee_donne_le_francais(self):
        reponse = self.client.get(URL_STATISTIQUES, HTTP_ACCEPT_LANGUAGE='es')
        self.assertEqual(
            reponse.data['detail'], "Vous n'avez pas le droit de consulter les statistiques.",
        )

    def test_erreur_metier_formatee_dans_la_langue_demandee(self):
        reponse = self.client.patch(
            URL_PROFIL, {'latitude': '5.3'}, format='json', HTTP_ACCEPT_LANGUAGE='en-GB,en;q=0.9',
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            reponse.data['longitude'],
            ['Latitude and longitude go together: provide both or neither.'],
        )


class LangueDuCompteTests(APITestCase):
    """L2 et L3 : langue préférée à l'inscription et dans le profil."""

    def setUp(self):
        self.zone = creer_zone()

    def _inscrire(self, langue_requete=None, **valeurs):
        donnees = {
            'username': 'ama', 'password': MOT_DE_PASSE, 'nom': 'Kouassi', 'prenom': 'Ama',
            'telephone': '05 05 44 55 66', 'zone': self.zone.pk, 'point_eau_disponible': True,
            **valeurs,
        }
        entetes = {'HTTP_ACCEPT_LANGUAGE': langue_requete} if langue_requete else {}
        return self.client.post(URL_INSCRIPTION, donnees, format='json', **entetes)

    def test_inscription_prend_la_langue_de_la_requete(self):
        self.assertEqual(self._inscrire('en').status_code, status.HTTP_201_CREATED)
        self.assertEqual(Utilisateur.objects.get(username='ama').langue, 'en')

    def test_inscription_sans_en_tete_en_francais_et_choix_explicite_prioritaire(self):
        self._inscrire()
        self.assertEqual(Utilisateur.objects.get(username='ama').langue, 'fr')
        Utilisateur.objects.all().delete()
        self._inscrire('en', langue='fr')
        self.assertEqual(Utilisateur.objects.get(username='ama').langue, 'fr')

    def test_profil_lit_et_modifie_la_langue(self):
        utilisateur = creer_client().utilisateur
        self.client.force_authenticate(user=utilisateur)
        self.assertEqual(self.client.get(URL_PROFIL).data['langue'], 'fr')
        reponse = self.client.patch(URL_PROFIL, {'langue': 'en'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK, reponse.data)
        self.assertEqual(reponse.data['langue'], 'en')
        self.assertEqual(
            self.client.patch(URL_PROFIL, {'langue': 'de'}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )


class LangueDesNotificationsTests(APITestCase):
    """N5 : chaque destinataire reçoit le texte dans sa langue, quelle que soit la requête."""

    def test_un_texte_par_destinataire_selon_sa_langue(self):
        francophone, anglophone = creer_client().utilisateur, creer_client().utilisateur
        Utilisateur.objects.filter(pk=anglophone.pk).update(langue='en')
        with translation.override('fr'):
            notifier(
                [francophone, anglophone], TypeNotification.RESERVATION_CONFIRMEE,
                gettext_lazy("Réservation confirmée"), gettext_lazy("Rappel : lavage demain"),
            )
        textes = dict(Notification.objects.values_list('destinataire_id', 'titre'))
        self.assertEqual(textes[francophone.pk], 'Réservation confirmée')
        self.assertEqual(textes[anglophone.pk], 'Booking confirmed')

    def test_notification_metier_traduite_avec_le_creneau(self):
        client = creer_client()
        Utilisateur.objects.filter(pk=client.pk).update(langue='en')
        reservation = creer_reservation(client, creneau=Creneau.SOIR)
        with translation.override('fr'):
            notifications_reservations.reservation_confirmee(reservation)
        notification = Notification.objects.get()
        self.assertEqual(notification.titre, 'Booking confirmed')
        self.assertIn('Evening (8pm–midnight)', notification.message)
        self.assertTrue(notification.message.startswith('Your wash on '))


class CatalogueAnglaisTests(APITestCase):
    """Le catalogue anglais est complet et compilé (sinon le message resterait en français)."""

    def test_toutes_les_entrees_sont_traduites(self):
        po = pathlib.Path(settings.BASE_DIR) / 'locale' / 'en' / 'LC_MESSAGES' / 'django.po'
        texte = po.read_text(encoding='utf-8')
        self.assertNotIn('#, fuzzy', texte)
        vides = re.findall(r'^msgstr(?:\[\d\])? ""\n(?!")', texte.split('\n\n', 1)[1], re.M)
        self.assertEqual(vides, [])
        self.assertTrue(po.with_suffix('.mo').exists())

    def test_le_back_office_reste_accessible(self):
        self.client.force_login(creer_superuser())
        self.assertEqual(
            self.client.get(reverse('admin:index'), HTTP_ACCEPT_LANGUAGE='en').status_code, 200,
        )
