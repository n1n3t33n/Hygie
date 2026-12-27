"""
Routes sans répétition (Réf. 25) : la ressource principale d'une app est servie à la racine
de l'app, comme les notifications (/api/reservations/ et non /api/reservations/reservations/).
"""
from django.test import SimpleTestCase
from django.urls import Resolver404, resolve, reverse


class RoutesSansRepetitionTests(SimpleTestCase):

    ROUTES = {
        ('reservations:reservation-list-create', ()): '/api/reservations/',
        ('reservations:reservation-detail', (7,)): '/api/reservations/7/',
        ('reservations:reservation-annuler', (7,)): '/api/reservations/7/annuler/',
        ('reservations:reservation-confirmer', (7,)): '/api/reservations/7/confirmer/',
        ('reservations:reservation-terminer', (7,)): '/api/reservations/7/terminer/',
        ('reservations:vehicule-list-create', ()): '/api/reservations/vehicules/',
        ('paiements:paiement-list-create', ()): '/api/paiements/',
        ('paiements:paiement-detail', (7,)): '/api/paiements/7/',
        ('paiements:paiement-abonnement-list-create', ()): '/api/paiements/paiements-abonnement/',
        ('missions:mission-list-create', ()): '/api/missions/',
        ('missions:mission-detail', (7,)): '/api/missions/7/',
        ('missions:mission-demarrer', (7,)): '/api/missions/7/demarrer/',
        ('missions:mission-terminer', (7,)): '/api/missions/7/terminer/',
        ('missions:tournee-list-create', ()): '/api/missions/tournees/',
    }

    def test_chaque_route_a_son_chemin_court(self):
        for (nom, arguments), chemin in self.ROUTES.items():
            with self.subTest(nom=nom):
                self.assertEqual(reverse(nom, args=arguments), chemin)

    def test_les_anciens_chemins_repetes_n_existent_plus(self):
        for chemin in (
            '/api/reservations/reservations/', '/api/paiements/paiements/',
            '/api/missions/missions/',
        ):
            with self.subTest(chemin=chemin), self.assertRaises(Resolver404):
                resolve(chemin)
