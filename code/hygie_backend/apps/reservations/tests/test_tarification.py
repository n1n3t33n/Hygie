"""
Prix selon le type de véhicule et forfait mensuel des abonnements (décision du 26/12/2026) :
règles TV1-TV4, F1-F4, PX1-PX4, M1-M3 et API des catalogues.
"""
import datetime
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.paiements.models import ModePaiement, PaiementAbonnement
from apps.reservations.models import Creneau, StatutReservation, TypeVehicule
from apps.reservations.services import abonnements as service_abonnements
from apps.reservations.services import forfaits
from apps.reservations.services import formules as regles_formules
from apps.reservations.services import reservations as service
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import (
    GROUPE_TARIFS, aujourd_hui, creer_abonnement, creer_administrateur, creer_client,
    creer_formule, creer_reservation, creer_superuser, creer_type_vehicule, creer_vehicule, dans,
)

URL_TYPES = reverse('reservations:type-vehicule-list-create')
URL_FORMULES = reverse('reservations:formule-abonnement-list-create')
URL_RESERVATIONS = reverse('reservations:reservation-list-create')


def url_type(type_vehicule):
    return reverse('reservations:type-vehicule-detail', args=[type_vehicule.pk])


def url_mois(abonnement):
    return reverse('reservations:abonnement-mois', args=[abonnement.pk])


def reserver(client, date=None, creneau=Creneau.MATIN, **autres):
    return service.creer_reservation(
        client=client, date_reservation=date or dans(2), creneau=creneau, **autres,
    )


def payer_le_mois(abonnement, jour, montant='1000'):
    debut, _ = forfaits.periode_contenant(abonnement, jour)
    return PaiementAbonnement.objects.create(
        abonnement=abonnement, debut_periode=debut, montant=Decimal(montant),
        mode_paiement=ModePaiement.WAVE, date_paiement=datetime.datetime.now(datetime.UTC),
    )


class CatalogueTypesVehiculeApiTests(APITestCase):
    """TV1 à TV3."""

    def setUp(self):
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))
        self.a_definir = creer_type_vehicule('Camion', prix=None)
        self.ancien = creer_type_vehicule('Moto', actif=False)

    def test_un_visiteur_ne_voit_que_les_types_proposes(self):
        reponse = self.client.get(URL_TYPES)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([t['nom'] for t in reponse.data], ['Berline'])
        self.assertEqual(reponse.data[0]['prix'], '5000.00')
        self.assertTrue(reponse.data[0]['propose'])

    def test_un_administrateur_des_tarifs_voit_tous_les_types(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        reponse = self.client.get(URL_TYPES)
        self.assertEqual([t['nom'] for t in reponse.data], ['Berline', 'Camion', 'Moto'])

    def test_un_administrateur_des_tarifs_cree_puis_change_le_prix(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        reponse = self.client.post(URL_TYPES, {'nom': '  SUV   4x4 ', 'prix': '7500'})
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['nom'], 'SUV 4x4')
        reponse = self.client.patch(url_type(self.berline), {'prix': '6000'})
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.berline.refresh_from_db()
        self.assertEqual(self.berline.prix, Decimal('6000'))

    def test_tv2_prix_nul_et_nom_deja_pris_refuses(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        reponse = self.client.post(URL_TYPES, {'nom': 'Pick-up', 'prix': '0'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('prix', reponse.data)
        reponse = self.client.post(URL_TYPES, {'nom': 'BERLINE', 'prix': '1000'})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nom', reponse.data)

    def test_tv3_pas_de_suppression_et_un_client_ne_modifie_rien(self):
        # Le groupe n'a pas delete_typevehicule (refus 403) et la vue n'offre pas DELETE (405).
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        self.assertIn(
            self.client.delete(url_type(self.berline)).status_code,
            (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED),
        )
        self.assertTrue(TypeVehicule.objects.filter(pk=self.berline.pk).exists())
        self.client.force_authenticate(user=creer_client().utilisateur)
        reponse = self.client.patch(url_type(self.berline), {'prix': '1'})
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)


class CatalogueFormulesApiTests(APITestCase):
    """F1 à F3."""

    def setUp(self):
        creer_type_vehicule('Berline', prix=Decimal('5000'))
        creer_type_vehicule('Camion', prix=None)  # non proposé : pas de prix calculé
        self.formule = creer_formule('Essentiel', lavages_par_mois=4, remise=Decimal('15'))
        creer_formule('Ancienne', actif=False)

    def test_un_visiteur_voit_les_formules_actives_et_leur_prix_par_type(self):
        reponse = self.client.get(URL_FORMULES)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual([f['nom'] for f in reponse.data], ['Essentiel'])
        self.assertEqual(reponse.data[0]['prix_par_type'], [
            {'id_type_vehicule': reponse.data[0]['prix_par_type'][0]['id_type_vehicule'],
             'nom': 'Berline', 'prix_mensuel': '17000.00'},
        ])

    def test_f2_remise_de_100_et_zero_lavage_refuses(self):
        self.client.force_authenticate(user=creer_administrateur(GROUPE_TARIFS).utilisateur)
        reponse = self.client.post(URL_FORMULES, {
            'nom': 'Gratuit', 'lavages_par_mois': 0, 'remise': '100',
        })
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('lavages_par_mois', reponse.data)
        self.assertIn('remise', reponse.data)

    def test_f3_prix_mensuel_arrondi_au_franc(self):
        prix = regles_formules.calculer_prix_mensuel(
            lavages_par_mois=3, remise=Decimal('12.5'), prix_lavage=Decimal('3333'),
        )
        self.assertEqual(prix, Decimal('8749'))  # 3 × 3 333 × 0,875 = 8 749,125


class PrixReservationTests(TestCase):
    """PX1 et PX2."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))

    def test_px2_le_montant_est_le_prix_du_type_puis_il_est_fige(self):
        reservation = reserver(self.client_hygie, type_vehicule=self.berline)
        self.assertEqual(reservation.montant, Decimal('5000'))
        self.berline.prix = Decimal('9000')
        self.berline.save()
        reservation.refresh_from_db()
        self.assertEqual(reservation.montant, Decimal('5000'))

    def test_px1_sans_vehicule_le_type_est_obligatoire(self):
        with self.assertRaises(ErreurMetier) as contexte:
            reserver(self.client_hygie)
        self.assertEqual(contexte.exception.champ, 'type_vehicule')

    def test_px1_avec_un_vehicule_c_est_son_type(self):
        suv = creer_type_vehicule('SUV', prix=Decimal('7500'))
        vehicule = creer_vehicule(self.client_hygie, type_vehicule=suv)
        reservation = reserver(self.client_hygie, vehicule=vehicule)
        self.assertEqual((reservation.type_vehicule, reservation.montant), (suv, Decimal('7500')))

    def test_px1_un_type_different_de_celui_du_vehicule_est_refuse(self):
        vehicule = creer_vehicule(self.client_hygie, type_vehicule=creer_type_vehicule('SUV'))
        with self.assertRaises(ErreurMetier) as contexte:
            reserver(self.client_hygie, vehicule=vehicule, type_vehicule=self.berline)
        self.assertEqual(contexte.exception.champ, 'type_vehicule')

    def test_tv4_un_type_desactive_ou_sans_prix_n_est_pas_reservable(self):
        for type_vehicule in (creer_type_vehicule(actif=False), creer_type_vehicule(prix=None)):
            with self.subTest(type_vehicule=type_vehicule.nom):
                with self.assertRaises(ErreurMetier) as contexte:
                    reserver(self.client_hygie, type_vehicule=type_vehicule)
                self.assertEqual(contexte.exception.champ, 'type_vehicule')


class PrixReservationApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))

    def test_la_reponse_donne_le_montant_et_le_reste_a_payer(self):
        reponse = self.client.post(URL_RESERVATIONS, {
            'date_reservation': dans(2).isoformat(), 'creneau': 'matin',
            'type_vehicule': self.berline.pk, 'montant': '1',
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['montant'], '5000.00')  # le montant envoyé est ignoré
        self.assertEqual(reponse.data['montant_paye'], '0.00')
        self.assertEqual(reponse.data['reste_a_payer'], '5000.00')
        self.assertEqual(reponse.data['type_vehicule_nom'], 'Berline')
        detail = self.client.get(reverse(
            'reservations:reservation-detail', args=[reponse.data['id_reservation']],
        ))
        self.assertEqual(detail.data['reste_a_payer'], '5000.00')

    def test_sans_type_ni_vehicule_400_sur_type_vehicule(self):
        reponse = self.client.post(URL_RESERVATIONS, {
            'date_reservation': dans(2).isoformat(), 'creneau': 'matin',
        })
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('type_vehicule', reponse.data)


class SouscriptionForfaitTests(TestCase):
    """A4 et F4."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))
        self.formule = creer_formule(lavages_par_mois=4, remise=Decimal('15'))

    def _souscrire(self, **valeurs):
        donnees = {
            'client': self.client_hygie, 'formule': self.formule,
            'type_vehicule': self.berline, 'date_debut': aujourd_hui(),
        }
        donnees.update(valeurs)
        return service_abonnements.creer_abonnement(**donnees)

    def test_a4_les_valeurs_du_forfait_sont_figees(self):
        abonnement = self._souscrire()
        self.assertEqual(
            (abonnement.lavages_par_mois, abonnement.remise, abonnement.prix_mensuel),
            (4, Decimal('15'), Decimal('17000')),
        )
        self.formule.lavages_par_mois, self.berline.prix = 8, Decimal('9000')
        self.formule.save()
        self.berline.save()
        abonnement.refresh_from_db()
        self.assertEqual((abonnement.lavages_par_mois, abonnement.prix_mensuel), (4, Decimal('17000')))

    def test_f4_formule_desactivee_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._souscrire(formule=creer_formule(actif=False))
        self.assertEqual(contexte.exception.champ, 'formule')

    def test_tv4_type_non_propose_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._souscrire(type_vehicule=creer_type_vehicule(prix=None))
        self.assertEqual(contexte.exception.champ, 'type_vehicule')


class QuotaDuForfaitTests(TestCase):
    """PX3, PX4 et M2 : 2 lavages compris par mois, berline à 5 000 FCFA."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))
        self.abonnement = creer_abonnement(
            self.client_hygie, debut=aujourd_hui(), type_vehicule=self.berline,
            formule=creer_formule(lavages_par_mois=2, remise=Decimal('10')),
        )

    def _reserver(self, jours, creneau=Creneau.MATIN, **autres):
        autres.setdefault('type_vehicule', self.berline)
        return reserver(
            self.client_hygie, date=dans(jours), creneau=creneau, abonnement=self.abonnement,
            **autres,
        )

    def test_px3_compris_dans_le_quota_puis_prix_normal_au_dela(self):
        premier, second = self._reserver(1), self._reserver(2)
        troisieme = self._reserver(3)
        self.assertEqual([premier.montant, second.montant], [Decimal('0'), Decimal('0')])
        self.assertEqual(troisieme.montant, Decimal('5000'))

    def test_m2_annuler_un_lavage_compris_libere_sa_place(self):
        premier = self._reserver(1)
        self._reserver(2)
        service.annuler_reservation(premier, acteur_est_admin=True)
        self.assertEqual(self._reserver(3).montant, Decimal('0'))

    def test_px3_un_vehicule_d_un_autre_type_est_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._reserver(1, type_vehicule=creer_type_vehicule('SUV'))
        self.assertEqual(contexte.exception.champ, 'abonnement')

    def test_px4_lavage_compris_en_attente_tant_que_le_mois_n_est_pas_paye(self):
        self.assertEqual(self._reserver(1).statut, StatutReservation.EN_ATTENTE)

    def test_px4_lavage_compris_confirme_si_le_mois_est_deja_paye(self):
        payer_le_mois(self.abonnement, dans(1))
        self.assertEqual(self._reserver(1).statut, StatutReservation.CONFIRMEE)

    def test_px4_un_lavage_hors_quota_reste_en_attente_meme_mois_paye(self):
        payer_le_mois(self.abonnement, dans(1))
        self._reserver(1)
        self._reserver(2)
        self.assertEqual(self._reserver(3).statut, StatutReservation.EN_ATTENTE)


class MoisAbonnementTests(TestCase):
    """M1 : mois comptés à partir de la date de début."""

    def test_le_mois_suivant_garde_le_jour_ou_prend_le_dernier_jour(self):
        self.assertEqual(forfaits.ajouter_mois(datetime.date(2027, 1, 31), 1), datetime.date(2027, 2, 28))
        self.assertEqual(forfaits.ajouter_mois(datetime.date(2028, 1, 31), 1), datetime.date(2028, 2, 29))
        self.assertEqual(forfaits.ajouter_mois(datetime.date(2027, 11, 15), 3), datetime.date(2028, 2, 15))

    def test_periode_contenant_une_date(self):
        abonnement = creer_abonnement(creer_client(), debut=aujourd_hui())
        abonnement.date_debut = datetime.date(2027, 1, 31)
        self.assertEqual(
            forfaits.periode_contenant(abonnement, datetime.date(2027, 3, 1)),
            (datetime.date(2027, 2, 28), datetime.date(2027, 3, 30)),
        )
        self.assertEqual(
            forfaits.periode_contenant(abonnement, datetime.date(2027, 1, 31)),
            (datetime.date(2027, 1, 31), datetime.date(2027, 2, 27)),
        )

    def test_le_dernier_mois_s_arrete_a_la_date_de_fin(self):
        abonnement = creer_abonnement(creer_client(), debut=aujourd_hui())
        abonnement.date_debut, abonnement.date_fin = datetime.date(2027, 1, 10), datetime.date(2027, 2, 20)
        self.assertEqual(
            forfaits.periode_contenant(abonnement, datetime.date(2027, 2, 15)),
            (datetime.date(2027, 2, 10), datetime.date(2027, 2, 20)),
        )
        with self.assertRaises(ErreurMetier):
            forfaits.periode_contenant(abonnement, datetime.date(2027, 2, 21))


class EtatDuMoisApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(
            self.client_hygie, debut=aujourd_hui(),
            type_vehicule=creer_type_vehicule(prix=Decimal('5000')),
            formule=creer_formule(lavages_par_mois=4, remise=Decimal('15')),
        )
        self.client.force_authenticate(user=self.client_hygie.utilisateur)

    def test_le_client_voit_le_quota_et_le_reste_a_payer_du_mois(self):
        reserver(self.client_hygie, date=dans(1), abonnement=self.abonnement,
                 type_vehicule=self.abonnement.type_vehicule)
        payer_le_mois(self.abonnement, aujourd_hui(), '5000')
        reponse = self.client.get(url_mois(self.abonnement))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data['debut'], aujourd_hui().isoformat())
        self.assertEqual(
            (reponse.data['lavages_utilises'], reponse.data['lavages_restants']), (1, 3),
        )
        self.assertEqual(reponse.data['prix_mensuel'], '17000.00')
        self.assertEqual(reponse.data['reste_a_payer'], '12000.00')
        self.assertTrue(reponse.data['paye'])

    def test_date_hors_abonnement_400_et_abonnement_d_un_autre_404(self):
        reponse = self.client.get(url_mois(self.abonnement), {'date': dans(-1).isoformat()})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('date', reponse.data)
        etranger = creer_abonnement(creer_client(), debut=aujourd_hui())
        self.assertEqual(self.client.get(url_mois(etranger)).status_code, status.HTTP_404_NOT_FOUND)


class BackOfficeTarificationTests(APITestCase):
    """L'admin Django passe par les services : souscription, fin, transitions, prix."""

    def setUp(self):
        self.client.force_login(creer_superuser())
        self.client_hygie = creer_client()
        self.berline = creer_type_vehicule('Berline', prix=Decimal('5000'))
        self.formule = creer_formule(lavages_par_mois=4, remise=Decimal('15'))

    def test_souscription_dans_l_admin_fige_le_forfait(self):
        reponse = self.client.post(reverse('admin:reservations_abonnement_add'), {
            'client': self.client_hygie.pk, 'formule': self.formule.pk,
            'type_vehicule': self.berline.pk, 'date_debut': aujourd_hui().isoformat(),
        })
        self.assertEqual(reponse.status_code, 302)
        abonnement = self.client_hygie.abonnements.get()
        self.assertEqual(abonnement.prix_mensuel, Decimal('17000'))

    def test_fin_refusee_tant_qu_une_reservation_reste_apres(self):
        abonnement = creer_abonnement(
            self.client_hygie, debut=aujourd_hui(), formule=self.formule, type_vehicule=self.berline,
        )
        creer_reservation(self.client_hygie, date=dans(5), abonnement=abonnement)
        url = reverse('admin:reservations_abonnement_change', args=[abonnement.pk])
        reponse = self.client.post(url, {'date_fin': dans(3).isoformat()})
        self.assertEqual(reponse.status_code, 200)
        abonnement.refresh_from_db()
        self.assertIsNone(abonnement.date_fin)
        reponse = self.client.post(url, {'date_fin': dans(10).isoformat()})
        self.assertEqual(reponse.status_code, 302)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.date_fin, dans(10))

    def test_action_confirmer_applique_les_regles_du_service(self):
        a_venir = creer_reservation(self.client_hygie, date=dans(2))
        echue = creer_reservation(self.client_hygie, date=dans(-1))
        self.client.post(reverse('admin:reservations_reservation_changelist'), {
            'action': 'confirmer', '_selected_action': [a_venir.pk, echue.pk],
        })
        a_venir.refresh_from_db()
        echue.refresh_from_db()
        self.assertEqual(a_venir.statut, StatutReservation.CONFIRMEE)
        self.assertEqual(echue.statut, StatutReservation.EN_ATTENTE)

    def test_prix_nul_refuse_dans_l_admin(self):
        reponse = self.client.post(reverse('admin:reservations_typevehicule_add'), {
            'nom': 'Pick-up', 'prix': '0', 'actif': 'on',
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(TypeVehicule.objects.filter(nom='Pick-up').exists())
