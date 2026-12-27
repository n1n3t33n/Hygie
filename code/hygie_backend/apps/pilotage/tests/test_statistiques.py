"""Statistiques de pilotage (Réf. 67) : accès, période et calculs."""
import datetime
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.comptes.models import Client
from apps.evaluations.services import avis as service_avis
from apps.evaluations.tests.fabriques import creer_avis, creer_mission, creer_signalement
from apps.paiements.models import Paiement, Remboursement
from apps.pilotage.services import statistiques as service
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.tests.fabriques import (
    aujourd_hui, creer_administrateur, creer_agent, creer_client, creer_reservation,
    creer_superuser, dans,
)

GROUPE_STATISTIQUES = 'Administrateur - Consulter les statistiques'
URL = reverse('pilotage:statistiques')


def _payer(reservation, montant, mode='wave', il_y_a_jours=0):
    return Paiement.objects.create(
        reservation=reservation, montant=Decimal(montant), mode_paiement_id=mode,
        date_paiement=timezone.now() - datetime.timedelta(days=il_y_a_jours),
    )


def _rembourser(paiement, montant, il_y_a_jours=0):
    return Remboursement.objects.create(
        paiement=paiement, montant=Decimal(montant), mode_id='wave', motif='Annulation',
        date_remboursement=timezone.now() - datetime.timedelta(days=il_y_a_jours),
        enregistre_par=creer_superuser(),
    )


class PeriodeTests(APITestCase):

    def test_periode_par_defaut_du_premier_du_mois_a_aujourd_hui(self):
        du, au = service.periode_par_defaut()
        self.assertEqual((du, au), (aujourd_hui().replace(day=1), aujourd_hui()))

    def test_fin_avant_debut_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.verifier_periode(dans(1), dans(0))
        self.assertEqual(contexte.exception.champ, 'au')

    def test_periode_de_366_jours_acceptee_au_dela_refusee(self):
        service.verifier_periode(dans(-365), dans(0))
        with self.assertRaises(ErreurMetier):
            service.verifier_periode(dans(-366), dans(0))


class CalculsTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()

    def _statistiques(self):
        return service.statistiques(aujourd_hui(), aujourd_hui())

    def test_reservations_par_statut_dans_la_periode_seulement(self):
        creer_reservation(self.client_hygie, date=aujourd_hui(), statut=StatutReservation.CONFIRMEE)
        creer_reservation(creer_client(), date=aujourd_hui(), statut=StatutReservation.ANNULEE,
                          motif_annulation='client')
        creer_reservation(self.client_hygie, date=dans(-40), statut=StatutReservation.TERMINEE)
        reservations = self._statistiques()['reservations']
        self.assertEqual(reservations['total'], 2)
        self.assertEqual(reservations['par_statut'], {
            'en_attente': 0, 'confirmee': 1, 'annulee': 1, 'terminee': 0,
        })
        self.assertEqual(reservations['annulees_par_motif'], {
            'client': 1, 'administrateur': 0, 'expiration': 0,
        })

    def test_paiements_total_et_par_mode(self):
        reservation = creer_reservation(self.client_hygie, statut=StatutReservation.CONFIRMEE)
        _payer(reservation, '2000', 'wave')
        _payer(reservation, '3500.50', 'orange_money')
        _payer(reservation, '9999', 'wave', il_y_a_jours=40)
        paiements = self._statistiques()['paiements']
        self.assertEqual(paiements['nombre'], 2)
        self.assertEqual(paiements['montant_total'], '5500.50')
        self.assertEqual(paiements['par_mode']['wave'], {'nombre': 1, 'montant': '2000.00'})
        self.assertEqual(paiements['par_mode']['mtn_money'], {'nombre': 0, 'montant': '0.00'})
        self.assertEqual(paiements['montant_rembourse'], '0.00')
        self.assertEqual(paiements['montant_net'], '5500.50')

    def test_remboursements_comptes_selon_leur_date_et_deduits_du_net(self):
        reservation = creer_reservation(self.client_hygie, statut=StatutReservation.CONFIRMEE)
        paiement = _payer(reservation, '5000')
        ancien = _payer(reservation, '4000', il_y_a_jours=40)
        _rembourser(paiement, '1500.25')
        _rembourser(ancien, '700', il_y_a_jours=40)
        paiements = self._statistiques()['paiements']
        self.assertEqual(paiements['montant_total'], '5000.00')
        self.assertEqual(paiements['montant_rembourse'], '1500.25')
        self.assertEqual(paiements['montant_net'], '3499.75')

    def test_missions_avis_et_signalements(self):
        terminee = creer_mission(self.client_hygie, etat='terminee')
        autre_terminee = creer_mission(self.client_hygie, etat='terminee')
        en_cours = creer_mission(self.client_hygie, etat='en_cours')
        creer_mission(self.client_hygie, etat='planifiee')
        creer_avis(terminee, note=5)
        creer_avis(autre_terminee, note=2)
        creer_signalement(en_cours, 'agent')
        creer_signalement(terminee, 'client')
        resultat = self._statistiques()
        self.assertEqual(resultat['missions'], {'terminees': 2})
        self.assertEqual(resultat['avis'], {'nombre': 2, 'masques': 0, 'note_moyenne': 3.5})
        self.assertEqual(resultat['signalements'], {'total': 2, 'par_type': {'client': 1, 'agent': 1}})

    def test_les_avis_masques_sont_exclus_de_la_moyenne_et_comptes_a_part(self):
        for note, masque in ((5, False), (1, True), (3, False)):
            avis = creer_avis(creer_mission(self.client_hygie, etat='terminee'), note=note)
            if masque:
                service_avis.masquer_avis(avis, 'Propos injurieux')
        self.assertEqual(
            self._statistiques()['avis'], {'nombre': 2, 'masques': 1, 'note_moyenne': 4.0},
        )

    def test_sans_donnees_la_note_moyenne_est_nulle(self):
        resultat = service.statistiques(dans(-10), dans(-5))
        self.assertIsNone(resultat['avis']['note_moyenne'])
        self.assertEqual(resultat['paiements']['montant_total'], '0.00')
        self.assertEqual(resultat['paiements']['montant_rembourse'], '0.00')
        self.assertEqual(resultat['paiements']['montant_net'], '0.00')

    def test_nouveaux_clients_de_la_periode(self):
        creer_client()
        self.assertEqual(self._statistiques()['clients'], {'nouveaux': Client.objects.count()})
        self.assertEqual(service.statistiques(dans(-10), dans(-5))['clients'], {'nouveaux': 0})


class AccesStatistiquesTests(APITestCase):

    def test_anonyme_401(self):
        self.assertEqual(self.client.get(URL).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_client_agent_et_administrateur_sans_groupe_403(self):
        for profil in (creer_client(), creer_agent(), creer_administrateur()):
            self.client.force_authenticate(user=profil.utilisateur)
            self.assertEqual(self.client.get(URL).status_code, status.HTTP_403_FORBIDDEN)

    def test_administrateur_du_groupe_statistiques_200(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_STATISTIQUES).utilisateur)
        reponse = self.client.get(URL)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['periode'], {
            'du': aujourd_hui().replace(day=1).isoformat(), 'au': aujourd_hui().isoformat(),
        })

    def test_superuser_et_periode_explicite(self):
        self.client.force_authenticate(user=creer_superuser())
        reponse = self.client.get(URL, {'du': dans(-7).isoformat(), 'au': aujourd_hui().isoformat()})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['periode']['du'], dans(-7).isoformat())

    def test_periode_invalide_400_sur_le_champ(self):
        self.client.force_authenticate(user=creer_superuser())
        self.assertIn('du', self.client.get(URL, {'du': 'hier'}).data)
        inversee = self.client.get(URL, {'du': dans(1).isoformat(), 'au': dans(0).isoformat()})
        self.assertEqual(inversee.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('au', inversee.data)
