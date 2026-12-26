"""Mot de passe oublié par e-mail, code à 6 chiffres (décision du 22/12/2026)."""
import re
import secrets
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from apps.comptes.models.code_reinitialisation import CodeReinitialisation
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.services import reinitialisation as service

# Mots de passe de test tirés au hasard à chaque lancement : aucun secret écrit en dur.
MOT_DE_PASSE = f'Ancien-{secrets.token_hex(8)}-A1'
NOUVEAU_MOT_DE_PASSE = f'Nouveau-{secrets.token_hex(8)}-B2'
AUTRE_MOT_DE_PASSE = f'Autre-{secrets.token_hex(8)}-C3'
EMAIL = 'awa@mail.ci'
CODE_FAUX = '000000'
NOW_PATH = 'django.utils.timezone.now'


class BaseMotDePasseOublieTests(APITestCase):
    taux = '1000/minute'

    def setUp(self):
        cache.clear()
        patch = mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {'mot_de_passe_oublie': self.taux})
        patch.start()
        self.addCleanup(patch.stop)
        self.url_demande = reverse('comptes:mot-de-passe-oublie')
        self.url_confirmation = reverse('comptes:mot-de-passe-oublie-confirmer')
        self.utilisateur = Utilisateur.objects.create_user(username='awa', password=MOT_DE_PASSE, email=EMAIL)

    def _demander(self, email=EMAIL):
        return self.client.post(self.url_demande, {'email': email})

    def _confirmer(self, code, nouveau=NOUVEAU_MOT_DE_PASSE, email=EMAIL):
        return self.client.post(self.url_confirmation, {
            'email': email, 'code': code, 'nouveau_mot_de_passe': nouveau,
        })

    def _code_recu(self):
        correspondance = re.search(r'\b(\d{6})\b', mail.outbox[-1].body)
        self.assertIsNotNone(correspondance)
        return correspondance.group(1)


class DemandeCodeTests(BaseMotDePasseOublieTests):

    def test_adresse_connue_envoie_un_email_avec_le_code(self):
        reponse = self._demander()
        self.assertEqual(reponse.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [EMAIL])
        self.assertIn('15 minutes', message.body)
        self.assertIn("ignorez ce message", message.body)
        self.assertEqual(len(self._code_recu()), 6)

    def test_adresse_inconnue_meme_reponse_sans_email(self):
        connue = self._demander()
        inconnue = self._demander('personne@mail.ci')
        self.assertEqual(inconnue.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(inconnue.data, connue.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_compte_inactif_meme_reponse_sans_email(self):
        self.utilisateur.is_active = False
        self.utilisateur.save()
        reponse = self._demander()
        self.assertEqual(reponse.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(CodeReinitialisation.objects.count(), 0)

    def test_adresse_insensible_a_la_casse(self):
        self._demander('AWA@Mail.CI')
        self.assertEqual(len(mail.outbox), 1)

    def test_code_stocke_hache_jamais_en_clair(self):
        self._demander()
        code = self._code_recu()
        enregistre = CodeReinitialisation.objects.get()
        self.assertNotEqual(enregistre.code_hache, code)
        self.assertNotIn(code, enregistre.code_hache)
        self.assertEqual(enregistre.tentatives, 0)
        self.assertIsNone(enregistre.utilise_le)
        self.assertEqual(enregistre.expire_le - enregistre.cree_le > timedelta(minutes=14), True)

    def test_plafond_de_trois_codes_par_heure(self):
        for _ in range(3):
            self.assertEqual(self._demander().status_code, status.HTTP_202_ACCEPTED)
        quatrieme = self._demander()
        self.assertEqual(quatrieme.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(len(mail.outbox), 3)
        self.assertEqual(CodeReinitialisation.objects.count(), 3)

    def test_plafond_leve_apres_une_heure(self):
        for _ in range(3):
            self._demander()
        with mock.patch(NOW_PATH, return_value=timezone.now() + timedelta(hours=1, minutes=1)):
            self._demander()
        self.assertEqual(len(mail.outbox), 4)

    def test_email_invalide_ou_absent_refuse(self):
        self.assertEqual(self._demander('pas-un-email').status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.post(self.url_demande, {}).status_code, status.HTTP_400_BAD_REQUEST)

    def test_zeros_initiaux_conserves(self):
        with mock.patch.object(service.secrets, 'randbelow', return_value=42):
            self.assertEqual(service.generer_code(), '000042')

    def test_route_anonyme_meme_avec_jeton_invalide(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer jeton.invalide')
        self.assertEqual(self._demander().status_code, status.HTTP_202_ACCEPTED)


class ConfirmationCodeTests(BaseMotDePasseOublieTests):

    def _connexion(self, mot_de_passe):
        return self.client.post('/api/auth/login/', {'identifiant': 'awa', 'password': mot_de_passe})

    def test_bon_code_change_le_mot_de_passe(self):
        self._demander()
        reponse = self._confirmer(self._code_recu())
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(self._connexion(MOT_DE_PASSE).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self._connexion(NOUVEAU_MOT_DE_PASSE).status_code, status.HTTP_200_OK)
        self.assertIsNotNone(CodeReinitialisation.objects.get().utilise_le)

    def test_mauvais_code_incremente_les_tentatives_message_generique(self):
        self._demander()
        reponse = self._confirmer(CODE_FAUX if self._code_recu() != CODE_FAUX else '111111')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reponse.data['code'], [service.MESSAGE_CODE_INVALIDE])
        self.assertEqual(CodeReinitialisation.objects.get().tentatives, 1)
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password(MOT_DE_PASSE))

    def test_cinq_tentatives_puis_refus_meme_avec_le_bon_code(self):
        self._demander()
        bon = self._code_recu()
        faux = '111111' if bon != '111111' else '222222'
        for _ in range(service.MAX_TENTATIVES):
            self.assertEqual(self._confirmer(faux).status_code, status.HTTP_400_BAD_REQUEST)
        reponse = self._confirmer(bon)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reponse.data['code'], [service.MESSAGE_CODE_INVALIDE])
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password(MOT_DE_PASSE))

    def test_adresse_inconnue_meme_message(self):
        reponse = self._confirmer(CODE_FAUX, email='personne@mail.ci')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reponse.data['code'], [service.MESSAGE_CODE_INVALIDE])

    def test_compte_inactif_refuse(self):
        self._demander()
        code = self._code_recu()
        self.utilisateur.is_active = False
        self.utilisateur.save()
        self.assertEqual(self._confirmer(code).status_code, status.HTTP_400_BAD_REQUEST)

    def test_code_expire_refuse(self):
        self._demander()
        code = self._code_recu()
        with mock.patch(NOW_PATH, return_value=timezone.now() + timedelta(minutes=16)):
            reponse = self._confirmer(code)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reponse.data['code'], [service.MESSAGE_CODE_INVALIDE])

    def test_code_encore_valide_juste_avant_expiration(self):
        self._demander()
        code = self._code_recu()
        with mock.patch(NOW_PATH, return_value=timezone.now() + timedelta(minutes=14)):
            self.assertEqual(self._confirmer(code).status_code, status.HTTP_200_OK)

    def test_code_deja_utilise_refuse(self):
        self._demander()
        code = self._code_recu()
        self.assertEqual(self._confirmer(code).status_code, status.HTTP_200_OK)
        reponse = self._confirmer(code, nouveau=AUTRE_MOT_DE_PASSE)
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_nouvelle_demande_invalide_l_ancien_code(self):
        with mock.patch.object(service, 'generer_code', side_effect=['111111', '222222']):
            self._demander()
            self._demander()
        self.assertEqual(self._confirmer('111111').status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self._confirmer('222222').status_code, status.HTTP_200_OK)

    def test_politique_de_mot_de_passe_appliquee_sans_consommer_le_code(self):
        self._demander()
        code = self._code_recu()
        reponse = self._confirmer(code, nouveau='123')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nouveau_mot_de_passe', reponse.data)
        self.assertIsNone(CodeReinitialisation.objects.get().utilise_le)
        self.assertEqual(self._confirmer(code).status_code, status.HTTP_200_OK)

    def test_champs_manquants_refuses(self):
        reponse = self.client.post(self.url_confirmation, {'email': EMAIL})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_sessions_ouvertes_fermees(self):
        refresh = self.client.post(
            '/api/auth/login/', {'identifiant': 'awa', 'password': MOT_DE_PASSE},
        ).data['refresh']
        self._demander()
        self.assertEqual(self._confirmer(self._code_recu()).status_code, status.HTTP_200_OK)
        reponse = self.client.post(reverse('token_refresh'), {'refresh': refresh})
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)


class LimitationTests(BaseMotDePasseOublieTests):
    taux = '2/minute'

    def test_429_au_dela_du_taux_sur_la_demande(self):
        self.assertEqual(self._demander().status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(self._demander().status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(self._demander().status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_429_au_dela_du_taux_sur_la_confirmation(self):
        self._confirmer(CODE_FAUX)
        self._confirmer(CODE_FAUX)
        self.assertEqual(self._confirmer(CODE_FAUX).status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_taux_par_defaut_defini_dans_les_reglages(self):
        from django.conf import settings
        self.assertIn('mot_de_passe_oublie', settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'])
