"""Remboursements enregistrés hors application (décision du 22/12/2026) : règles R1 à R4, API, admin."""
import datetime
from decimal import Decimal

from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import MoyenPaiement, Paiement, Remboursement
from apps.paiements.services import paiements as service_paiements
from apps.paiements.services import remboursements as service
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import (
    creer_administrateur, creer_agent, creer_client, creer_reservation, creer_superuser, dans,
)

GROUPE_PAIEMENTS = 'Administrateur - Gérer les paiements'
URL_LISTE = reverse('paiements:remboursement-list-create')


def _payer(reservation, montant='5000'):
    return Paiement.objects.create(
        reservation=reservation, montant=Decimal(montant), mode_paiement_id='wave',
        date_paiement=timezone.now(),
    )


def _rembourser(paiement, montant='1000', par=None, **autres):
    return service.enregistrer_remboursement(
        paiement=paiement, montant=Decimal(montant),
        mode=MoyenPaiement.objects.get(code='wave'),
        motif=autres.pop('motif', 'Lavage annulé'), enregistre_par=par or creer_superuser(), **autres,
    )


class ServiceRemboursementTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(
            self.client_hygie, date=dans(3), statut=StatutReservation.ANNULEE,
        )
        self.paiement = _payer(self.reservation)

    def test_nominal_enregistre_avec_l_auteur_et_la_date_par_defaut(self):
        auteur = creer_superuser()
        remboursement = _rembourser(self.paiement, '2000', par=auteur, motif='  Annulation  ')
        self.assertEqual(remboursement.enregistre_par, auteur)
        self.assertEqual(remboursement.motif, 'Annulation')
        self.assertLessEqual(remboursement.date_remboursement, timezone.now())

    def test_r1_remboursement_total_exact_accepte(self):
        _rembourser(self.paiement, '5000')
        self.assertEqual(service.montant_deja_rembourse(self.paiement), Decimal('5000'))

    def test_r1_depassement_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _rembourser(self.paiement, '5000.01')
        self.assertEqual(contexte.exception.champ, 'montant')
        self.assertFalse(Remboursement.objects.exists())

    def test_r1_depassement_avec_remboursements_cumules(self):
        _rembourser(self.paiement, '3000')
        _rembourser(self.paiement, '1500')
        with self.assertRaises(ErreurMetier) as contexte:
            _rembourser(self.paiement, '600')
        self.assertEqual(contexte.exception.champ, 'montant')
        self.assertIn('500.00', contexte.exception.message)
        self.assertEqual(Remboursement.objects.count(), 2)

    def test_r2_possible_sur_une_reservation_terminee(self):
        terminee = creer_reservation(self.client_hygie, date=dans(-1), statut=StatutReservation.TERMINEE)
        _rembourser(_payer(terminee), '500', motif='Geste commercial')
        self.assertEqual(Remboursement.objects.count(), 1)

    def test_r3_le_statut_de_la_reservation_ne_change_pas(self):
        confirmee = creer_reservation(self.client_hygie, date=dans(4), statut=StatutReservation.CONFIRMEE)
        _rembourser(_payer(confirmee), '5000')
        confirmee.refresh_from_db()
        self.assertEqual(confirmee.statut, StatutReservation.CONFIRMEE)

    def test_montant_nul_ou_negatif_refuse(self):
        for montant in ('0', '-5'):
            with self.assertRaises(ErreurMetier) as contexte:
                _rembourser(self.paiement, montant)
            self.assertEqual(contexte.exception.champ, 'montant')

    def test_date_future_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            _rembourser(self.paiement, date_remboursement=timezone.now() + datetime.timedelta(hours=1))
        self.assertEqual(contexte.exception.champ, 'date_remboursement')

    def test_motif_vide_ou_blanc_refuse(self):
        for motif in ('', '   '):
            with self.assertRaises(ErreurMetier) as contexte:
                _rembourser(self.paiement, motif=motif)
            self.assertEqual(contexte.exception.champ, 'motif')


class RemboursementApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.reservation = creer_reservation(
            self.client_hygie, date=dans(3), statut=StatutReservation.ANNULEE,
        )
        self.paiement = _payer(self.reservation)
        self.admin = creer_administrateur(GROUPE_PAIEMENTS).utilisateur
        self.donnees = {
            'paiement': self.paiement.pk, 'montant': '2000', 'mode': 'wave', 'motif': 'Annulation client',
        }

    def test_administrateur_habilite_enregistre_et_devient_l_auteur(self):
        autre = creer_superuser()
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, {**self.donnees, 'enregistre_par': autre.pk})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['enregistre_par'], self.admin.pk)
        self.assertEqual(reponse.data['reservation'], self.reservation.pk)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.ANNULEE)

    def test_erreurs_de_regle_en_400_sur_le_bon_champ(self):
        self.client.force_authenticate(user=self.admin)
        cas = [
            ({'montant': '5000.01'}, 'montant'),
            ({'motif': ''}, 'motif'),
            ({'montant': '0'}, 'montant'),
            ({'mode': 'especes'}, 'mode'),
            ({'date_remboursement': (timezone.now() + datetime.timedelta(days=1)).isoformat()},
             'date_remboursement'),
        ]
        for corrections, champ in cas:
            reponse = self.client.post(URL_LISTE, {**self.donnees, **corrections})
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST, corrections)
            self.assertIn(champ, reponse.data)
        self.assertFalse(Remboursement.objects.exists())

    def test_admin_sans_capacite_refuse_en_lecture_et_ecriture(self):
        self.client.force_authenticate(user=creer_administrateur().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_en_lecture_seule_ne_peut_pas_enregistrer(self):
        groupe = Group.objects.create(name='Lecteur remboursements')
        groupe.permissions.set(
            Group.objects.get(name=GROUPE_PAIEMENTS).permissions.filter(codename='view_remboursement'),
        )
        lecteur = creer_administrateur('Lecteur remboursements').utilisateur
        self.client.force_authenticate(user=lecteur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)

    def test_client_ne_peut_pas_enregistrer_mais_lit_les_siens_uniquement(self):
        mien = _rembourser(self.paiement, '1000')
        etranger = _rembourser(_payer(creer_reservation(creer_client(), date=dans(2))), '500')
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.assertEqual(self.client.post(URL_LISTE, self.donnees).status_code, status.HTTP_403_FORBIDDEN)
        reponse = self.client.get(URL_LISTE)
        self.assertEqual([r['id_remboursement'] for r in reponse.data['results']], [mien.pk])
        url_etranger = reverse('paiements:remboursement-detail', args=[etranger.pk])
        self.assertEqual(self.client.get(url_etranger).status_code, status.HTTP_404_NOT_FOUND)
        url_mien = reverse('paiements:remboursement-detail', args=[mien.pk])
        self.assertEqual(self.client.get(url_mien).status_code, status.HTTP_200_OK)

    def test_agent_et_anonyme_refuses(self):
        self.client.force_authenticate(user=creer_agent().utilisateur)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(URL_LISTE).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_ni_modification_ni_suppression(self):
        remboursement = _rembourser(self.paiement)
        url = reverse('paiements:remboursement-detail', args=[remboursement.pk])
        self.client.force_authenticate(user=self.admin)
        for methode in (self.client.put, self.client.patch, self.client.delete):
            self.assertEqual(methode(url, self.donnees).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

    def test_filtres_par_paiement_et_par_reservation(self):
        autre_reservation = creer_reservation(self.client_hygie, date=dans(5))
        autre_paiement = _payer(autre_reservation)
        _rembourser(self.paiement)
        _rembourser(autre_paiement)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get(URL_LISTE).data['count'], 2)
        self.assertEqual(self.client.get(URL_LISTE, {'paiement': self.paiement.pk}).data['count'], 1)
        self.assertEqual(self.client.get(URL_LISTE, {'reservation': autre_reservation.pk}).data['count'], 1)
        self.assertEqual(self.client.get(URL_LISTE, {'paiement': 'abc'}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            self.client.get(URL_LISTE, {'reservation': 'x'}).status_code, status.HTTP_400_BAD_REQUEST,
        )

    def test_pagination_par_20(self):
        for _ in range(21):
            _rembourser(self.paiement, '1', par=self.admin)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(len(self.client.get(URL_LISTE).data['results']), 20)


class MontantRembourseDuPaiementTests(APITestCase):

    def test_le_paiement_expose_la_somme_remboursee_sans_requete_par_ligne(self):
        client_hygie = creer_client()
        for jours in (2, 3, 4):
            _rembourser(_payer(creer_reservation(client_hygie, date=dans(jours))), '1000')
        premier = Paiement.objects.first()
        _rembourser(premier, '250.50')
        admin = creer_administrateur(GROUPE_PAIEMENTS).utilisateur
        self.client.force_authenticate(user=admin)
        url = reverse('paiements:paiement-list-create')
        with self.assertNumQueries(4):  # session/permissions de l'utilisateur, comptage, liste
            reponse = self.client.get(url)
        montants = {p['id_paiement']: p['montant_rembourse'] for p in reponse.data['results']}
        self.assertEqual(montants[premier.pk], '1250.50')
        self.assertEqual(sorted(montants.values()), ['1000.00', '1000.00', '1250.50'])

    def test_un_paiement_neuf_montre_zero_rembourse(self):
        reservation = creer_reservation(creer_client(), date=dans(2))
        admin = creer_administrateur(GROUPE_PAIEMENTS).utilisateur
        self.client.force_authenticate(user=admin)
        reponse = self.client.post(
            reverse('paiements:paiement-list-create'),
            {'reservation': reservation.pk, 'montant': '5000', 'mode_paiement': 'wave'},
        )
        self.assertEqual(reponse.data['montant_rembourse'], '0.00')


class RemboursementBackOfficeTests(APITestCase):

    def test_lecture_seule_dans_l_admin(self):
        paiement = _payer(creer_reservation(creer_client(), date=dans(2)))
        remboursement = _rembourser(paiement)
        self.client.force_login(creer_superuser())
        self.assertEqual(self.client.get(reverse('admin:paiements_remboursement_changelist')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:paiements_remboursement_add')).status_code, 403)
        url = reverse('admin:paiements_remboursement_delete', args=[remboursement.pk])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Remboursement.objects.filter(pk=remboursement.pk).exists())
