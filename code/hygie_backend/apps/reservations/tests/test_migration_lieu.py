"""
Migration 0009_copier_zone_client : chaque réservation existante reçoit la zone actuelle
de son client (lieu figé, décision du 22/12/2026).
"""
import datetime

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

AVANT = [('comptes', '0008_client_dernier_lieu'), ('reservations', '0008_reservation_lieu')]
APRES = [('reservations', '0010_reservation_zone_obligatoire')]


def _migrer(cible):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(cible)
    return executor.loader.project_state(cible).apps


def _dernier_etat():
    return MigrationExecutor(connection).loader.graph.leaf_nodes()


def _vider_les_reservations():
    """
    Réservations créées sous un ancien schéma : la migration 0011 (tarification) refuse de
    s'appliquer tant qu'il en reste, puisqu'elle ne peut pas inventer leur prix.
    """
    with connection.cursor() as curseur:
        curseur.execute('DELETE FROM reservation')


class CopieZoneClientMigrationTests(TransactionTestCase):
    # Restaure après le test les données créées par les migrations (groupes d'administrateur).
    serialized_rollback = True

    def tearDown(self):
        _vider_les_reservations()
        _migrer(_dernier_etat())  # rend une base complète aux tests suivants

    def test_les_reservations_existantes_prennent_la_zone_du_client(self):
        anciennes = _migrer(AVANT)
        Zone = anciennes.get_model('comptes', 'Zone')
        Utilisateur = anciennes.get_model('comptes', 'Utilisateur')
        Client = anciennes.get_model('comptes', 'Client')
        Reservation = anciennes.get_model('reservations', 'Reservation')
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        client = Client.objects.create(
            utilisateur=Utilisateur.objects.create(username='migration'),
            telephone='0700000000', zone=zone,
        )
        reservation = Reservation.objects.create(
            client=client, date_reservation=datetime.date(2026, 12, 30), creneau='matin',
        )

        nouvelles = _migrer(APRES)

        copiee = nouvelles.get_model('reservations', 'Reservation').objects.get(pk=reservation.pk)
        self.assertEqual(copiee.zone_id, zone.pk)
        self.assertEqual(copiee.repere, '')
