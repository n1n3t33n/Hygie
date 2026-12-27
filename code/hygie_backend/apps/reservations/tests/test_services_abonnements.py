"""Règles A1, A2 et A3 du service abonnements (services/abonnements.py)."""
from django.test import TestCase

from apps.reservations.models import Abonnement, StatutReservation
from apps.reservations.services import abonnements as service
from apps.reservations.services.exceptions import AnnulationAConfirmer, ErreurMetier

from .fabriques import (
    aujourd_hui, creer_abonnement, creer_client, creer_formule, creer_reservation,
    creer_type_vehicule, dans,
)


class CreationAbonnementTests(TestCase):

    def setUp(self):
        self.client_hygie = creer_client()

    def _souscrire(self, debut, fin=None, client=None):
        return service.creer_abonnement(
            client=client or self.client_hygie, formule=creer_formule(),
            type_vehicule=creer_type_vehicule(),
            date_debut=debut, date_fin=fin,
        )

    def test_souscription_a_partir_d_aujourd_hui_acceptee(self):
        abonnement = self._souscrire(aujourd_hui())
        self.assertIsNone(abonnement.date_fin)

    def test_date_de_debut_passee_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._souscrire(dans(-1))
        self.assertEqual(contexte.exception.champ, 'date_debut')

    def test_fin_avant_le_debut_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._souscrire(dans(5), fin=dans(4))
        self.assertEqual(contexte.exception.champ, 'date_fin')


class NonChevauchementTests(TestCase):
    """A2 : bornes incluses ; une fin vide signifie « sans fin »."""

    def setUp(self):
        self.client_hygie = creer_client()
        creer_abonnement(self.client_hygie, debut=aujourd_hui(), fin=dans(10))

    def _souscrire(self, debut, fin=None, client=None):
        return service.creer_abonnement(
            client=client or self.client_hygie, formule=creer_formule(),
            type_vehicule=creer_type_vehicule(),
            date_debut=debut, date_fin=fin,
        )

    def test_commencer_le_jour_de_fin_du_precedent_refuse(self):
        with self.assertRaises(ErreurMetier) as contexte:
            self._souscrire(dans(10))
        self.assertEqual(contexte.exception.champ, 'date_debut')

    def test_commencer_le_lendemain_de_la_fin_accepte(self):
        self.assertIsNotNone(self._souscrire(dans(11)).pk)

    def test_un_abonnement_sans_fin_bloque_toute_periode_ulterieure(self):
        self._souscrire(dans(11))
        with self.assertRaises(ErreurMetier):
            self._souscrire(dans(200), fin=dans(210))

    def test_un_autre_client_n_est_pas_concerne(self):
        self.assertIsNotNone(self._souscrire(aujourd_hui(), client=creer_client()).pk)


class ModificationDateFinTests(TestCase):
    """A1 : seule date_fin change, et la période revérifiée ne doit chevaucher aucune autre."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(self.client_hygie, debut=aujourd_hui(), fin=dans(10))

    def test_fin_avant_le_debut_refusee(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_date_fin(self.abonnement, dans(-1))
        self.assertEqual(contexte.exception.champ, 'date_fin')

    def test_prolonger_sans_reservation_accepte(self):
        service.modifier_date_fin(self.abonnement, dans(30))
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.date_fin, dans(30))

    def test_retirer_la_fin_refuse_si_un_abonnement_suivant_existe(self):
        creer_abonnement(self.client_hygie, debut=dans(11), fin=None)
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_date_fin(self.abonnement, None)
        self.assertEqual(contexte.exception.champ, 'date_fin')
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.date_fin, dans(10))


class RaccourcissementAvecReservationsTests(TestCase):
    """A3 : raccourcir exige l'accord explicite si des réservations dépassent la nouvelle fin."""

    def setUp(self):
        self.client_hygie = creer_client()
        self.abonnement = creer_abonnement(self.client_hygie, debut=aujourd_hui(), fin=None)
        self.reservation = creer_reservation(self.client_hygie, date=dans(5), abonnement=self.abonnement)

    def _date_fin_en_base(self):
        return Abonnement.objects.get(pk=self.abonnement.pk).date_fin

    def test_sans_reponse_la_question_est_posee_avec_la_liste(self):
        with self.assertRaises(AnnulationAConfirmer) as contexte:
            service.modifier_date_fin(self.abonnement, dans(3))
        self.assertEqual(contexte.exception.reservations, [self.reservation])
        self.assertIsNone(self._date_fin_en_base())

    def test_reponse_non_rien_n_est_modifie(self):
        with self.assertRaises(ErreurMetier) as contexte:
            service.modifier_date_fin(self.abonnement, dans(3), annuler_reservations=False)
        self.assertNotIsInstance(contexte.exception, AnnulationAConfirmer)
        self.assertIsNone(self._date_fin_en_base())
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.EN_ATTENTE)

    def test_reponse_oui_les_reservations_sont_annulees_et_la_fin_modifiee(self):
        service.modifier_date_fin(self.abonnement, dans(3), annuler_reservations=True)
        self.assertEqual(self._date_fin_en_base(), dans(3))
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.statut, StatutReservation.ANNULEE)

    def test_une_reservation_deja_annulee_ne_declenche_pas_la_question(self):
        self.reservation.statut = StatutReservation.ANNULEE
        self.reservation.save(update_fields=['statut'])
        service.modifier_date_fin(self.abonnement, dans(3))
        self.assertEqual(self._date_fin_en_base(), dans(3))

    def test_tout_est_refuse_si_une_reservation_ne_peut_pas_etre_annulee(self):
        # Abonnement commencé hier : le client ne peut plus annuler une réservation du jour (RG4).
        abonnement = creer_abonnement(creer_client(), debut=dans(-1), fin=None)
        du_jour = creer_reservation(abonnement.client, date=aujourd_hui(), abonnement=abonnement)
        with self.assertRaises(ErreurMetier):
            service.modifier_date_fin(abonnement, dans(-1), annuler_reservations=True)
        abonnement.refresh_from_db()
        du_jour.refresh_from_db()
        self.assertIsNone(abonnement.date_fin)
        self.assertEqual(du_jour.statut, StatutReservation.EN_ATTENTE)

    def test_un_administrateur_peut_annuler_une_reservation_du_jour(self):
        abonnement = creer_abonnement(creer_client(), debut=dans(-1), fin=None)
        du_jour = creer_reservation(abonnement.client, date=aujourd_hui(), abonnement=abonnement)
        service.modifier_date_fin(
            abonnement, dans(-1), annuler_reservations=True, acteur_est_admin=True,
        )
        du_jour.refresh_from_db()
        self.assertEqual(du_jour.statut, StatutReservation.ANNULEE)
