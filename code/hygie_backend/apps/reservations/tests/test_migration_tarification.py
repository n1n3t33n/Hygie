"""
Migration 0011_tarification_types_vehicule : les véhicules existants sont convertis vers la
table des types, sans prix inventé ; d'anciennes réservations bloquent la migration.
"""
import datetime

from django.test import TransactionTestCase

from .test_migration_lieu import _dernier_etat, _migrer, _vider_les_reservations

# comptes 0010 : le téléphone était encore porté par le profil Client.
AVANT = [('comptes', '0010_code_reinitialisation'), ('reservations', '0010_reservation_zone_obligatoire')]
APRES = [('reservations', '0011_tarification_types_vehicule')]


def _client(anciennes):
    Zone = anciennes.get_model('comptes', 'Zone')
    Utilisateur = anciennes.get_model('comptes', 'Utilisateur')
    Client = anciennes.get_model('comptes', 'Client')
    zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
    return Client.objects.create(
        utilisateur=Utilisateur.objects.create(username='migration-tarif'),
        telephone='0700000000', zone=zone,
    ), zone


class MigrationTarificationTests(TransactionTestCase):
    # Restaure après le test les données créées par les migrations (groupes d'administrateur).
    serialized_rollback = True

    def tearDown(self):
        _vider_les_reservations()
        _migrer(_dernier_etat())  # rend une base complète aux tests suivants

    def test_les_types_des_vehicules_existants_deviennent_des_types_sans_prix(self):
        anciennes = _migrer(AVANT)
        client, _ = _client(anciennes)
        Vehicule = anciennes.get_model('reservations', 'Vehicule')
        berline = Vehicule.objects.create(client=client, immatriculation='AB1', type_vehicule='berline')
        suv = Vehicule.objects.create(client=client, immatriculation='AB2', type_vehicule='suv_4x4')
        Vehicule.objects.create(client=client, immatriculation='AB3', type_vehicule='berline')

        nouvelles = _migrer(APRES)

        TypeVehicule = nouvelles.get_model('reservations', 'TypeVehicule')
        self.assertEqual(
            sorted(TypeVehicule.objects.values_list('nom', 'prix', 'actif')),
            [('Berline', None, True), ('SUV / 4x4', None, True)],
        )
        Vehicule = nouvelles.get_model('reservations', 'Vehicule')
        self.assertEqual(Vehicule.objects.get(pk=berline.pk).type_vehicule.nom, 'Berline')
        self.assertEqual(Vehicule.objects.get(pk=suv.pk).type_vehicule.nom, 'SUV / 4x4')

    def test_une_ancienne_reservation_bloque_la_migration_sans_inventer_de_prix(self):
        anciennes = _migrer(AVANT)
        client, zone = _client(anciennes)
        anciennes.get_model('reservations', 'Reservation').objects.create(
            client=client, zone=zone, date_reservation=datetime.date(2026, 12, 30),
            creneau='matin',
        )
        with self.assertRaisesMessage(RuntimeError, "sans l'inventer"):
            _migrer(APRES)
