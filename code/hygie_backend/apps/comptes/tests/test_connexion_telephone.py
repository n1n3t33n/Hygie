"""
Connexion par téléphone, e-mail ou nom d'utilisateur, et un numéro par compte (décisions du
26/12/2026 : règles T1 à T3 de services/telephones.py, C1 à C3 de services/connexion.py).
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.comptes.models.agent import Agent
from apps.comptes.models.client import Client
from apps.comptes.admin import UtilisateurChangeForm, UtilisateurCreationForm
from apps.comptes.models.zone import Zone
from apps.comptes.services import connexion, telephones
from apps.comptes.services.exceptions import ErreurMetier

Utilisateur = get_user_model()
MOT_DE_PASSE = 'MotDePasse#2026Solide'
URL_LOGIN = '/api/auth/login/'


class NormalisationTelephoneTests(TestCase):
    """T2 : numéros ivoiriens, toujours enregistrés en +225 suivi des 10 chiffres."""

    def test_formats_acceptes(self):
        for saisie in ('07 07 12 34 56', '0707123456', '07.07.12.34.56', '07-07-12-34-56',
                       '+225 07 07 12 34 56', '+2250707123456', '002250707123456',
                       '2250707123456'):
            with self.subTest(saisie=saisie):
                self.assertEqual(telephones.normaliser_telephone(saisie), '+2250707123456')

    def test_numero_fixe_accepte(self):
        self.assertEqual(telephones.normaliser_telephone('27 22 44 55 66'), '+2252722445566')

    def test_numero_etranger_refuse_pour_la_v1(self):
        for saisie in ('+33 6 12 34 56 78', '0033612345678'):
            with self.subTest(saisie=saisie), self.assertRaises(ErreurMetier) as refus:
                telephones.normaliser_telephone(saisie)
            self.assertEqual(refus.exception.message, telephones.MESSAGE_ETRANGER)

    def test_numero_illisible_refuse(self):
        for saisie in ('07071234', '070712345678', '9707123456', 'abc', '07 07 12 34 5x'):
            with self.subTest(saisie=saisie), self.assertRaises(ErreurMetier) as refus:
                telephones.normaliser_telephone(saisie)
            self.assertEqual(refus.exception.champ, 'telephone')

    def test_une_autre_erreur_d_integrite_n_est_pas_prise_pour_un_doublon(self):
        erreur = IntegrityError('violates not-null constraint "utilisateur_autre"')
        with self.assertRaises(IntegrityError):
            telephones.erreur_d_unicite(erreur)
        self.assertEqual(
            telephones.erreur_d_unicite(
                IntegrityError('duplicate key "utilisateur_email_unique_insensible_casse"'),
            ).champ, 'email',
        )

    def test_numero_vide_refuse(self):
        with self.assertRaises(ErreurMetier) as refus:
            telephones.normaliser_telephone('   ')
        self.assertEqual(refus.exception.message, telephones.MESSAGE_VIDE)


class _Base(APITestCase):

    def setUp(self):
        cache.clear()  # compteur d'échecs de connexion (règle C4)
        self.zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        self.superuser = Utilisateur.objects.create_superuser(
            username='patron', password=MOT_DE_PASSE,
        )

    def _client(self, username='awa', telephone='+2250707123456', email='awa@mail.ci'):
        utilisateur = Utilisateur.objects.create_user(
            username=username, password=MOT_DE_PASSE, email=email, telephone=telephone,
        )
        Client.objects.create(utilisateur=utilisateur, zone=self.zone)
        return utilisateur

    def _inscription(self, **valeurs):
        donnees = {
            'username': 'kofi', 'password': MOT_DE_PASSE, 'nom': 'Yao', 'prenom': 'Kofi',
            'telephone': '05 05 11 22 33', 'zone': self.zone.pk, 'point_eau_disponible': True,
        }
        donnees.update(valeurs)
        return self.client.post(reverse('comptes:client-inscription'), donnees, format='json')


class UnTelephoneParCompteTests(_Base):
    """T1 et T3, à l'inscription, à la création par l'Administrateur et dans le profil."""

    def test_inscription_enregistre_le_numero_normalise_sur_le_compte(self):
        reponse = self._inscription()
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED, reponse.data)
        self.assertEqual(reponse.data['telephone'], '+2250505112233')
        self.assertEqual(Utilisateur.objects.get(username='kofi').telephone, '+2250505112233')

    def test_inscription_sans_telephone_refusee(self):
        reponse = self._inscription(telephone='')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('telephone', reponse.data)

    def test_inscription_avec_un_numero_deja_pris_refusee(self):
        self._client(telephone='+2250505112233')
        reponse = self._inscription(telephone='0505112233')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reponse.data['telephone'], [telephones.MESSAGE_TELEPHONE_PRIS])
        self.assertFalse(Utilisateur.objects.filter(username='kofi').exists())

    def test_numero_d_un_client_refuse_pour_un_agent(self):
        self._client(telephone='+2250707123456')
        self.client.force_authenticate(user=self.superuser)
        reponse = self.client.post(reverse('comptes:agent-list-create'), {
            'username': 'agent1', 'password': MOT_DE_PASSE, 'nom': 'Koné', 'prenom': 'Ali',
            'telephone': '07 07 12 34 56', 'role': 'agent_laveur',
        }, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('telephone', reponse.data)
        self.assertFalse(Agent.objects.exists())

    def test_profil_refuse_le_numero_d_un_autre_et_normalise_le_sien(self):
        self._client(username='awa', telephone='+2250707123456')
        moi = self._client(username='ali', telephone='+2250101010101', email='ali@mail.ci')
        self.client.force_authenticate(user=moi)
        url = reverse('comptes:profil-courant')
        refus = self.client.patch(url, {'telephone': '0707123456'}, format='json')
        self.assertEqual(refus.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('telephone', refus.data)
        accord = self.client.patch(url, {'telephone': '01 02 03 04 05'}, format='json')
        self.assertEqual(accord.status_code, status.HTTP_200_OK, accord.data)
        self.assertEqual(accord.data['telephone'], '+2250102030405')

    def test_gestion_refuse_un_numero_illisible(self):
        client = self._client()
        self.client.force_authenticate(user=self.superuser)
        url = reverse('comptes:client-detail', kwargs={'pk': client.pk})
        reponse = self.client.patch(url, {'telephone': '12'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('telephone', reponse.data)
        client.refresh_from_db()
        self.assertEqual(client.telephone, '+2250707123456')

    def test_nom_d_utilisateur_en_forme_de_telephone_ou_d_e_mail_refuse(self):
        for nom in ('0707000000', 'kofi@mail.ci'):
            with self.subTest(nom=nom):
                reponse = self._inscription(username=nom)
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('username', reponse.data)


class ConnexionParIdentifiantTests(_Base):
    """C1 et C2 : un seul champ identifiant, pour l'API et le back-office."""

    def setUp(self):
        super().setUp()
        self.awa = self._client(username='awa', telephone='+2250707123456', email='Awa@Mail.ci')

    def _connexion(self, identifiant, mot_de_passe=MOT_DE_PASSE):
        return self.client.post(
            URL_LOGIN, {'identifiant': identifiant, 'password': mot_de_passe}, format='json',
        )

    def test_connexion_par_telephone_e_mail_ou_nom(self):
        for identifiant in ('07 07 12 34 56', '+2250707123456', 'awa@mail.ci', 'awa'):
            with self.subTest(identifiant=identifiant):
                reponse = self._connexion(identifiant)
                self.assertEqual(reponse.status_code, status.HTTP_200_OK, reponse.data)
                jeton = AccessToken(reponse.data['access'])
                self.assertEqual(str(jeton['user_id']), str(self.awa.pk))
                self.assertEqual(jeton['telephone'], '+2250707123456')

    def test_mauvais_mot_de_passe_ou_inconnu_refuse(self):
        for identifiant, mot_de_passe in (('0707123456', 'faux'), ('0101010101', MOT_DE_PASSE),
                                          ('inconnu@mail.ci', MOT_DE_PASSE)):
            with self.subTest(identifiant=identifiant):
                reponse = self._connexion(identifiant, mot_de_passe)
                self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_compte_desactive_refuse(self):
        self.awa.is_active = False
        self.awa.save(update_fields=['is_active'])
        self.assertEqual(self._connexion('0707123456').status_code, status.HTTP_401_UNAUTHORIZED)

    def test_l_ancien_champ_username_n_est_plus_accepte(self):
        reponse = self.client.post(
            URL_LOGIN, {'username': 'awa', 'password': MOT_DE_PASSE}, format='json',
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('identifiant', reponse.data)

    def test_ancien_nom_d_utilisateur_en_forme_de_numero_se_connecte_encore(self):
        ancien = Utilisateur.objects.create_user(username='0505050505', password=MOT_DE_PASSE)
        reponse = self._connexion('0505050505')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(str(AccessToken(reponse.data['access'])['user_id']), str(ancien.pk))

    def test_back_office_accepte_le_telephone(self):
        self.awa.is_staff = True
        self.awa.save(update_fields=['is_staff'])
        self.assertTrue(self.client.login(username='0707123456', password=MOT_DE_PASSE))


@override_settings(CONNEXION_ECHECS_MAX=3, CONNEXION_BLOCAGE_MINUTES=15)
class BlocageApresEchecsTests(_Base):
    """C4 : trop de mots de passe faux pour un identifiant bloquent la connexion un moment."""

    def setUp(self):
        super().setUp()
        self.awa = self._client(username='awa', telephone='+2250707123456', email='awa@mail.ci')

    def _connexion(self, identifiant, mot_de_passe=MOT_DE_PASSE):
        return self.client.post(
            URL_LOGIN, {'identifiant': identifiant, 'password': mot_de_passe}, format='json',
        )

    def test_blocage_meme_avec_le_bon_mot_de_passe_quelle_que_soit_l_ecriture(self):
        for ecriture in ('0707123456', '07 07 12 34 56'):
            self.assertEqual(self._connexion(ecriture, 'faux').status_code, 401)
        reponse = self._connexion('+2250707123456', 'faux')
        self.assertEqual(reponse.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        message = str(connexion.MESSAGE_TROP_D_ECHECS)
        self.assertTrue(str(reponse.data['detail']).startswith(message))
        self.assertEqual(reponse['Retry-After'], str(15 * 60))
        bloque = self._connexion('07.07.12.34.56')
        self.assertEqual(bloque.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        # Les autres identifiants du compte ne sont pas bloqués par ce compteur.
        self.assertEqual(self._connexion('awa@mail.ci').status_code, status.HTTP_200_OK)

    def test_une_connexion_reussie_remet_le_compteur_a_zero(self):
        for _ in range(2):
            self._connexion('awa', 'faux')
        self.assertEqual(self._connexion('awa').status_code, status.HTTP_200_OK)
        for _ in range(2):
            self.assertEqual(self._connexion('awa', 'faux').status_code, 401)

    def test_le_back_office_applique_le_meme_blocage(self):
        self.awa.is_staff = True
        self.awa.save(update_fields=['is_staff'])
        for _ in range(3):
            self.assertFalse(self.client.login(username='0707123456', password='faux'))
        self.assertFalse(self.client.login(username='0707123456', password=MOT_DE_PASSE))


class FormulairesBackOfficeTests(_Base):
    """C3 et T1 à T3 dans le back-office."""

    def test_creation_refuse_un_nom_en_forme_de_numero(self):
        formulaire = UtilisateurCreationForm(data={
            'username': '0707000000', 'password1': MOT_DE_PASSE, 'password2': MOT_DE_PASSE,
        })
        self.assertFalse(formulaire.is_valid())
        self.assertIn('username', formulaire.errors)

    def _donnees(self, compte, **valeurs):
        donnees = {
            'username': compte.username, 'email': compte.email, 'telephone': compte.telephone,
            'first_name': '', 'last_name': '', 'langue': 'fr', 'is_active': True,
            'date_joined': '2026-12-26 10:00:00',
        }
        donnees.update(valeurs)
        return donnees

    def test_modification_normalise_et_refuse_un_numero_pris(self):
        self._client(username='awa', telephone='+2250707123456')
        ali = self._client(username='ali', telephone='+2250101010101', email='ali@mail.ci')
        pris = UtilisateurChangeForm(self._donnees(ali, telephone='0707123456'), instance=ali)
        self.assertFalse(pris.is_valid())
        self.assertIn('telephone', pris.errors)
        libre = UtilisateurChangeForm(self._donnees(ali, telephone='05 05 05 05 05'), instance=ali)
        self.assertTrue(libre.is_valid(), libre.errors)
        self.assertEqual(libre.cleaned_data['telephone'], '+2250505050505')

    def test_un_ancien_nom_ambigu_reste_modifiable_mais_ne_peut_pas_etre_choisi(self):
        ancien = Utilisateur.objects.create_user(username='0505050505', password=MOT_DE_PASSE)
        inchange = UtilisateurChangeForm(self._donnees(ancien), instance=ancien)
        self.assertTrue(inchange.is_valid(), inchange.errors)
        ali = self._client(username='ali', telephone='+2250101010101', email='ali@mail.ci')
        renomme = UtilisateurChangeForm(self._donnees(ali, username='ali@mail.ci'), instance=ali)
        self.assertFalse(renomme.is_valid())
        self.assertIn('username', renomme.errors)

    def test_pages_du_back_office_des_comptes(self):
        awa = self._client()
        self.client.force_login(self.superuser)
        for url in (reverse('admin:comptes_utilisateur_add'),
                    reverse('admin:comptes_utilisateur_change', args=[awa.pk]),
                    reverse('admin:comptes_utilisateur_changelist') + '?q=0707123456'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
