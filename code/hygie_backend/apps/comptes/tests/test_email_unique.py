"""
Unicité de l'adresse e-mail, insensible à la casse ; e-mail facultatif
(décision validée du 22/12/2026).
"""
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models.administrateur import Administrateur
from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.models.zone import Zone
from apps.comptes.services import emails as service_emails
from apps.comptes.services.exceptions import ErreurMetier

MOT_DE_PASSE = 'MotDePasse#2026Solide'


def creer_utilisateur(username, email=''):
    return Utilisateur.objects.create_user(username=username, password=MOT_DE_PASSE, email=email)


class EmailUniqueServiceEtBaseTests(TestCase):

    def test_adresse_prise_refusee_quelle_que_soit_la_casse(self):
        creer_utilisateur('awa', 'awa@mail.ci')
        with self.assertRaises(ErreurMetier) as contexte:
            service_emails.verifier_email_disponible('  AWA@Mail.CI ')
        self.assertEqual(contexte.exception.champ, 'email')

    def test_le_compte_garde_sa_propre_adresse(self):
        awa = creer_utilisateur('awa', 'awa@mail.ci')
        service_emails.verifier_email_disponible('Awa@mail.ci', awa)  # aucune erreur

    def test_adresse_vide_jamais_concernee(self):
        creer_utilisateur('a')
        creer_utilisateur('b')
        service_emails.verifier_email_disponible('')

    def test_contrainte_en_base(self):
        creer_utilisateur('awa', 'awa@mail.ci')
        with self.assertRaises(IntegrityError), transaction.atomic():
            creer_utilisateur('awa2', 'AWA@mail.ci')


class EmailUniqueApiTests(APITestCase):

    def setUp(self):
        self.zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        creer_utilisateur('existant', 'awa@mail.ci')

    def _inscription(self, username, email, telephone='+2250700000000'):
        return self.client.post(reverse('comptes:client-inscription'), {
            'username': username, 'password': MOT_DE_PASSE, 'email': email,
            'nom': 'Kouassi', 'prenom': 'Awa', 'telephone': telephone,
            'zone': self.zone.pk, 'point_eau_disponible': True,
        })

    def test_inscription_refusee_avec_une_adresse_prise(self):
        reponse = self._inscription('nouveau', 'Awa@Mail.ci')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', reponse.data)

    def test_inscription_sans_email_toujours_possible(self):
        self.assertEqual(self._inscription('sans1', '').status_code, status.HTTP_201_CREATED)
        # Un numéro par compte (décision du 26/12/2026) : le second client a le sien.
        self.assertEqual(
            self._inscription('sans2', '', telephone='+2250700000001').status_code,
            status.HTTP_201_CREATED,
        )

    def test_creation_d_agent_par_l_admin_refusee_avec_une_adresse_prise(self):
        admin = creer_utilisateur('admin')
        Administrateur.objects.create(utilisateur=admin)
        admin.groups.add(Group.objects.get(name='Administrateur - Gérer les utilisateurs'))
        self.client.force_authenticate(user=admin)
        reponse = self.client.post(reverse('comptes:agent-list-create'), {
            'username': 'agent1', 'password': MOT_DE_PASSE, 'email': 'AWA@mail.ci',
            'nom': 'Koné', 'prenom': 'Ali', 'telephone': '+2250500000000',
        })
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', reponse.data)

    def test_patch_me_refuse_l_adresse_d_un_autre_et_accepte_la_sienne(self):
        client = creer_utilisateur('cliente', 'cliente@mail.ci')
        Client.objects.create(utilisateur=client, zone=self.zone)
        self.client.force_authenticate(user=client)
        url = reverse('comptes:profil-courant')
        reponse = self.client.patch(url, {'email': 'awa@MAIL.ci'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', reponse.data)
        reponse = self.client.patch(url, {'email': 'Cliente@mail.ci'})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['email'], 'Cliente@mail.ci')
