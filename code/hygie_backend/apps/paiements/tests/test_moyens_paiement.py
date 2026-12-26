"""Moyens de paiement configurables (règles MP1 à MP4 de services/moyens_paiement.py)."""
from django.db.models import ProtectedError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import MoyenPaiement, Paiement
from apps.reservations.models import StatutReservation
from apps.reservations.tests.fabriques import (
    aujourd_hui, creer_administrateur, creer_client, creer_reservation, creer_superuser, dans,
)

GROUPE_TARIFS = 'Administrateur - Gérer les tarifs'
GROUPE_PAIEMENTS = 'Administrateur - Gérer les paiements'
URL_LISTE = reverse('paiements:moyen-paiement-list-create')


def url_detail(moyen):
    return reverse('paiements:moyen-paiement-detail', args=[moyen.pk])


class ListeMoyensTests(APITestCase):
    """MP1 : liste publique des moyens actifs, dans l'ordre choisi."""

    def test_moyens_repris_de_l_ancienne_liste(self):
        self.assertEqual(
            list(MoyenPaiement.objects.values_list('code', flat=True)),
            ['wave', 'orange_money', 'mtn_money'],
        )

    def test_un_visiteur_voit_les_moyens_actifs_dans_l_ordre(self):
        MoyenPaiement.objects.create(code='especes', nom='Espèces', ordre=0,
                                     instructions="À remettre à l'agent.")
        MoyenPaiement.objects.filter(code='mtn_money').update(actif=False)
        reponse = self.client.get(URL_LISTE)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([m['code'] for m in reponse.data], ['especes', 'wave', 'orange_money'])
        self.assertEqual(reponse.data[0]['instructions'], "À remettre à l'agent.")

    def test_un_administrateur_habilite_voit_aussi_les_moyens_desactives(self):
        MoyenPaiement.objects.filter(code='mtn_money').update(actif=False)
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        self.assertEqual(len(self.client.get(URL_LISTE).data), 3)


class GestionMoyensTests(APITestCase):
    """MP3, MP4 : ajout et modification par le groupe « Gérer les tarifs », sans suppression."""

    def setUp(self):
        self.admin = creer_administrateur(GROUPE_TARIFS).utilisateur
        self.wave = MoyenPaiement.objects.get(code='wave')

    def test_ajout_et_modification_par_un_administrateur_habilite(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(URL_LISTE, {'code': 'especes', 'nom': 'Espèces', 'ordre': 4})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED, reponse.data)
        self.assertTrue(reponse.data['actif'])
        modif = self.client.patch(
            url_detail(self.wave), {'instructions': 'Au 07 00 00 00 00', 'ordre': 9},
            format='json',
        )
        self.assertEqual(modif.status_code, status.HTTP_200_OK)
        self.wave.refresh_from_db()
        self.assertEqual((self.wave.instructions, self.wave.ordre), ('Au 07 00 00 00 00', 9))

    def test_le_code_ne_change_pas(self):
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.patch(url_detail(self.wave), {'code': 'wave2'}, format='json')
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('code', reponse.data)

    def test_pas_de_suppression_et_pas_d_acces_sans_droit(self):
        self.client.force_authenticate(user=self.admin)
        self.assertIn(self.client.delete(url_detail(self.wave)).status_code,
                      (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED))
        self.assertTrue(MoyenPaiement.objects.filter(pk=self.wave.pk).exists())
        self.client.force_authenticate(user=creer_client().utilisateur)
        self.assertEqual(self.client.post(URL_LISTE, {'code': 'x', 'nom': 'X'}).status_code,
                         status.HTTP_403_FORBIDDEN)


class MoyenDesactiveTests(APITestCase):
    """MP2 : un moyen désactivé est refusé pour un nouvel enregistrement, l'historique reste."""

    def setUp(self):
        self.reservation = creer_reservation(creer_client(), date=aujourd_hui())
        self.admin = creer_administrateur(GROUPE_PAIEMENTS).utilisateur

    def test_moyen_ajoute_utilisable_puis_refuse_une_fois_desactive(self):
        especes = MoyenPaiement.objects.create(code='especes', nom='Espèces')
        self.client.force_authenticate(user=self.admin)
        url = reverse('paiements:paiement-list-create')
        donnees = {'reservation': self.reservation.pk, 'montant': '1000', 'mode_paiement': 'especes'}
        premier = self.client.post(url, donnees)
        self.assertEqual(premier.status_code, status.HTTP_201_CREATED, premier.data)
        self.assertEqual(premier.data['mode_paiement'], 'especes')
        especes.actif = False
        especes.save(update_fields=['actif'])
        refus = self.client.post(url, donnees)
        self.assertEqual(refus.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mode_paiement', refus.data)
        # L'historique garde le moyen désactivé et la base en refuse la suppression.
        self.assertEqual(Paiement.objects.get().mode_paiement_id, 'especes')

        with self.assertRaises(ProtectedError):
            especes.delete()

    def test_remboursement_refuse_avec_un_moyen_desactive(self):
        reservation = creer_reservation(creer_client(), date=dans(3), statut=StatutReservation.ANNULEE)
        paiement = Paiement.objects.create(
            reservation=reservation, montant='5000', mode_paiement_id='wave',
            date_paiement='2026-12-20T10:00:00Z',
        )
        MoyenPaiement.objects.filter(code='wave').update(actif=False)
        self.client.force_authenticate(user=self.admin)
        reponse = self.client.post(reverse('paiements:remboursement-list-create'), {
            'paiement': paiement.pk, 'montant': '1000', 'mode': 'wave', 'motif': 'Annulation',
        })
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mode', reponse.data)


class BackOfficeMoyensTests(APITestCase):
    """Pages du back-office : liste, ajout, code figé en modification, pas de suppression."""

    def setUp(self):
        self.client.force_login(creer_superuser())

    def test_pages_et_code_fige(self):
        wave = MoyenPaiement.objects.get(code='wave')
        self.assertEqual(self.client.get(reverse('admin:paiements_moyenpaiement_changelist')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:paiements_moyenpaiement_add')).status_code, 200)
        page = self.client.get(reverse('admin:paiements_moyenpaiement_change', args=[wave.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('name="code"', page.content.decode())
        self.assertEqual(
            self.client.get(reverse('admin:paiements_moyenpaiement_delete', args=[wave.pk])).status_code,
            403,
        )

    def test_la_saisie_d_un_paiement_ne_propose_que_les_moyens_actifs(self):
        MoyenPaiement.objects.filter(code='mtn_money').update(actif=False)
        page = self.client.get(reverse('admin:paiements_paiement_add')).content.decode()
        self.assertIn('value="wave"', page)
        self.assertNotIn('value="mtn_money"', page)
