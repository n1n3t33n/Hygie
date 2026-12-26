"""
Migration comptes 0011_telephone_sur_utilisateur : les numéros des profils passent sur le
compte, normalisés ; un numéro partagé arrête la migration (aucun choix à la place de
l'Administrateur).
"""
from django.test import TransactionTestCase

from apps.reservations.tests.test_migration_lieu import (
    _dernier_etat, _migrer, _vider_les_reservations,
)

AVANT = [('comptes', '0010_code_reinitialisation')]
APRES = [('comptes', '0011_telephone_sur_utilisateur')]


class MigrationTelephoneTests(TransactionTestCase):
    # Restaure après le test les données créées par les migrations (groupes d'administrateur).
    serialized_rollback = True

    def tearDown(self):
        _vider_les_reservations()
        _migrer(_dernier_etat())  # rend une base complète aux tests suivants

    def _profils(self, anciennes, tel_client, tel_agent):
        Zone = anciennes.get_model('comptes', 'Zone')
        Utilisateur = anciennes.get_model('comptes', 'Utilisateur')
        Client = anciennes.get_model('comptes', 'Client')
        Agent = anciennes.get_model('comptes', 'Agent')
        zone = Zone.objects.create(nom='Cocody', type_zone='quartier_ouvert')
        client = Client.objects.create(
            utilisateur=Utilisateur.objects.create(username='mig-client'),
            telephone=tel_client, zone=zone,
        )
        agent = Agent.objects.create(
            utilisateur=Utilisateur.objects.create(username='mig-agent'), telephone=tel_agent,
        )
        return client, agent

    def test_les_numeros_passent_sur_le_compte_normalises(self):
        anciennes = _migrer(AVANT)
        client, agent = self._profils(anciennes, '07 07 12 34 56', '+225 05 05 11 22 33')

        nouvelles = _migrer(APRES)

        Utilisateur = nouvelles.get_model('comptes', 'Utilisateur')
        self.assertEqual(Utilisateur.objects.get(pk=client.pk).telephone, '+2250707123456')
        self.assertEqual(Utilisateur.objects.get(pk=agent.pk).telephone, '+2250505112233')

        # Retour arrière : le numéro normalisé revient sur le profil.
        anciennes = _migrer(AVANT)
        Client = anciennes.get_model('comptes', 'Client')
        self.assertEqual(Client.objects.get(pk=client.pk).telephone, '+2250707123456')

    def test_un_numero_partage_arrete_la_migration(self):
        anciennes = _migrer(AVANT)
        client, _ = self._profils(anciennes, '0707123456', '07 07 12 34 56')

        with self.assertRaisesMessage(RuntimeError, 'mig-agent, mig-client : même numéro'):
            _migrer(APRES)

        # La base est restée avant la migration : on corrige, puis elle passe.
        client.telephone = '0101010101'
        client.save(update_fields=['telephone'])
        _migrer(APRES)

    def test_un_compte_avec_deux_numeros_differents_arrete_la_migration(self):
        anciennes = _migrer(AVANT)
        client, _ = self._profils(anciennes, '0707123456', '0505112233')
        Agent = anciennes.get_model('comptes', 'Agent')
        double = Agent.objects.create(utilisateur_id=client.pk, telephone='0101010101')

        with self.assertRaisesMessage(RuntimeError, 'mig-client : plusieurs numéros'):
            _migrer(APRES)
        double.delete()  # rend une base migrable au nettoyage
