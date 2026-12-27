"""Choix du stockage des photos (settings/stockage.py) : disque par défaut, ou compatible S3."""
import os
import secrets
from unittest import mock
from urllib.parse import parse_qs, urlparse

import environ
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from hygie_backend.settings.stockage import (
    DISQUE, DUREE_LIENS_PAR_DEFAUT, STATIQUES, VARIABLES_S3, configurer_stockages,
)

# Valeurs fictives, clés tirées au hasard : aucun appel réseau n'est fait (la signature
# d'un lien est calculée en local) et aucun secret n'est écrit en dur.
S3_FICTIF = {
    'STOCKAGE_FICHIERS': 's3',
    'S3_BUCKET': 'photos-missions',
    'S3_ENDPOINT_URL': 'https://projet-test.storage.supabase.co/storage/v1/s3',
    'S3_REGION': 'eu-west-3',
    'S3_ACCESS_KEY_ID': secrets.token_hex(10),
    'S3_SECRET_ACCESS_KEY': secrets.token_hex(20),
}


def _stockages(variables):
    with mock.patch.dict(os.environ, variables, clear=True):
        return configurer_stockages(environ.Env())


class ConfigurationStockageTests(SimpleTestCase):
    def test_disque_par_defaut(self):
        stockages = _stockages({})

        self.assertEqual(stockages, {'default': DISQUE, 'staticfiles': STATIQUES})

    def test_s3_complet(self):
        options = _stockages(S3_FICTIF)['default']['OPTIONS']

        self.assertEqual(options['bucket_name'], 'photos-missions')
        self.assertEqual(options['endpoint_url'], S3_FICTIF['S3_ENDPOINT_URL'])
        self.assertEqual(options['addressing_style'], 'path')
        self.assertFalse(options['file_overwrite'])
        self.assertTrue(options['querystring_auth'])
        self.assertEqual(options['querystring_expire'], DUREE_LIENS_PAR_DEFAUT)

    def test_s3_duree_des_liens_reglable(self):
        options = _stockages({**S3_FICTIF, 'S3_DUREE_LIENS': '600'})['default']['OPTIONS']

        self.assertEqual(options['querystring_expire'], 600)

    def test_s3_incomplet_liste_toutes_les_variables_manquantes(self):
        incomplet = {'STOCKAGE_FICHIERS': 's3', 'S3_BUCKET': 'photos-missions'}

        with self.assertRaises(ImproperlyConfigured) as contexte:
            _stockages(incomplet)

        for variable in VARIABLES_S3.values():
            if variable != 'S3_BUCKET':
                self.assertIn(variable, str(contexte.exception))

    def test_mode_inconnu_refuse(self):
        with self.assertRaises(ImproperlyConfigured):
            _stockages({'STOCKAGE_FICHIERS': 'postgres'})

    def test_lien_de_photo_signe_vers_le_bucket_prive(self):
        from storages.backends.s3 import S3Storage

        stockage = S3Storage(**_stockages(S3_FICTIF)['default']['OPTIONS'])
        lien = urlparse(stockage.url('missions/photos/2026/12/avant.jpg'))

        self.assertEqual(lien.netloc, 'projet-test.storage.supabase.co')
        self.assertEqual(
            lien.path, '/storage/v1/s3/photos-missions/missions/photos/2026/12/avant.jpg',
        )
        parametres = parse_qs(lien.query)
        self.assertIn('X-Amz-Signature', parametres)
        self.assertEqual(parametres['X-Amz-Expires'], [str(DUREE_LIENS_PAR_DEFAUT)])
