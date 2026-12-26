"""
Lieu du lavage figé sur la réservation, dernier lieu mémorisé sur le profil
(décision validée du 22/12/2026).
"""
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.reservations.services import reservations as service
from apps.reservations.services.exceptions import ErreurMetier

from .fabriques import REPERE_PAR_DEFAUT, creer_client, creer_type_vehicule, creer_zone, dans

URL_LISTE = reverse('reservations:reservation-list-create')
LATITUDE = Decimal('5.359951')
LONGITUDE = Decimal('-3.996641')


def reserver(client, lieu=None, **autres):
    autres.setdefault('type_vehicule', creer_type_vehicule())
    return service.creer_reservation(
        client=client, date_reservation=dans(2), creneau='matin', lieu=lieu, **autres,
    )


class LieuDeReservationServiceTests(TestCase):

    def setUp(self):
        self.zone = creer_zone('Cocody Angré')
        self.client_hygie = creer_client(zone=self.zone)

    def test_sans_lieu_envoye_le_dernier_lieu_du_profil_est_repris(self):
        reservation = reserver(self.client_hygie)
        self.assertEqual(reservation.zone, self.zone)
        self.assertEqual(reservation.repere, REPERE_PAR_DEFAUT)
        self.assertIsNone(reservation.latitude)

    def test_lieu_envoye_remplace_entierement_le_precedent(self):
        self.client_hygie.latitude, self.client_hygie.longitude = LATITUDE, LONGITUDE
        self.client_hygie.save()
        reservation = reserver(self.client_hygie, lieu={'repere': 'Bureau, Plateau'})
        self.assertEqual(reservation.repere, 'Bureau, Plateau')
        self.assertEqual(reservation.zone, self.zone)  # zone par défaut : celle du profil
        self.assertIsNone(reservation.latitude)        # l'ancienne position n'est pas mélangée

    def test_lieu_complet_avec_position_gps(self):
        autre_zone = creer_zone('Marcory')
        reservation = reserver(self.client_hygie, lieu={
            'zone': autre_zone, 'repere': '  Résidence Ivoire  ',
            'latitude': LATITUDE, 'longitude': LONGITUDE,
        })
        self.assertEqual(reservation.zone, autre_zone)
        self.assertEqual(reservation.repere, 'Résidence Ivoire')
        self.assertEqual((reservation.latitude, reservation.longitude), (LATITUDE, LONGITUDE))

    def test_le_lieu_utilise_est_memorise_par_defaut(self):
        autre_zone = creer_zone('Marcory')
        reserver(self.client_hygie, lieu={
            'zone': autre_zone, 'repere': 'Résidence Ivoire',
            'latitude': LATITUDE, 'longitude': LONGITUDE,
        })
        self.client_hygie.refresh_from_db()
        self.assertEqual(self.client_hygie.zone, autre_zone)
        self.assertEqual(self.client_hygie.repere, 'Résidence Ivoire')
        self.assertEqual(self.client_hygie.latitude, LATITUDE)

    def test_memoriser_lieu_faux_laisse_le_profil_intact(self):
        reserver(self.client_hygie, lieu={'repere': 'Chez ma mère'}, memoriser_lieu=False)
        self.client_hygie.refresh_from_db()
        self.assertEqual(self.client_hygie.repere, REPERE_PAR_DEFAUT)

    def test_repere_obligatoire(self):
        client_sans_repere = creer_client(repere='')
        with self.assertRaises(ErreurMetier) as contexte:
            reserver(client_sans_repere)
        self.assertEqual(contexte.exception.champ, 'repere')
        with self.assertRaises(ErreurMetier):
            reserver(self.client_hygie, lieu={'repere': '   '})

    def test_coordonnees_ensemble_ou_aucune(self):
        with self.assertRaises(ErreurMetier) as contexte:
            reserver(self.client_hygie, lieu={'repere': 'Ici', 'latitude': LATITUDE})
        self.assertEqual(contexte.exception.champ, 'longitude')

    def test_point_eau_du_lieu_rg1(self):
        with self.assertRaises(ErreurMetier):
            reserver(self.client_hygie, point_eau_disponible=False)
        client_sans_eau = creer_client(point_eau=False)
        reservation = reserver(client_sans_eau, point_eau_disponible=True)
        client_sans_eau.refresh_from_db()
        self.assertTrue(client_sans_eau.point_eau_disponible)  # mémorisé avec le lieu
        self.assertIsNotNone(reservation.pk)

    def test_un_changement_de_profil_ne_deplace_pas_la_reservation(self):
        reservation = reserver(self.client_hygie)
        self.client_hygie.zone = creer_zone('Yopougon')
        self.client_hygie.repere = 'Nouvelle maison'
        self.client_hygie.save()
        reservation.refresh_from_db()
        self.assertEqual(reservation.zone, self.zone)
        self.assertEqual(reservation.repere, REPERE_PAR_DEFAUT)

    def test_refus_ne_memorise_rien(self):
        reserver(self.client_hygie)
        with self.assertRaises(ErreurMetier):  # RG6 : même créneau
            reserver(self.client_hygie, lieu={'repere': 'Autre lieu'})
        self.client_hygie.refresh_from_db()
        self.assertEqual(self.client_hygie.repere, REPERE_PAR_DEFAUT)


class LieuDeReservationApiTests(APITestCase):

    def setUp(self):
        self.client_hygie = creer_client()
        self.client.force_authenticate(user=self.client_hygie.utilisateur)
        self.donnees = {
            'date_reservation': dans(2).isoformat(), 'creneau': 'matin',
            'type_vehicule': creer_type_vehicule().pk,
        }

    def test_creation_avec_lieu_et_lecture(self):
        zone = creer_zone('Marcory')
        reponse = self.client.post(URL_LISTE, {
            **self.donnees, 'zone': zone.pk, 'repere': 'Résidence Ivoire',
            'latitude': '5.359951', 'longitude': '-3.996641', 'memoriser_lieu': False,
        })
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['zone'], zone.pk)
        self.assertEqual(reponse.data['repere'], 'Résidence Ivoire')
        self.assertEqual(reponse.data['latitude'], '5.359951')
        self.assertNotIn('memoriser_lieu', reponse.data)
        self.assertNotIn('point_eau_disponible', reponse.data)

    def test_sans_lieu_reprend_le_profil(self):
        reponse = self.client.post(URL_LISTE, self.donnees)
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data['repere'], REPERE_PAR_DEFAUT)
        self.assertEqual(reponse.data['zone'], self.client_hygie.zone_id)

    def test_validations_400(self):
        cas = [
            ({'repere': ''}, 'repere'),
            ({'repere': 'Ici', 'latitude': '5.3'}, 'longitude'),
            ({'repere': 'Ici', 'latitude': '91', 'longitude': '0'}, 'latitude'),
            ({'repere': 'Ici', 'zone': 999999}, 'zone'),
        ]
        for lieu, champ in cas:
            with self.subTest(lieu=lieu):
                reponse = self.client.post(URL_LISTE, {**self.donnees, **lieu})
                self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(champ, reponse.data)
