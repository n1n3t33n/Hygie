"""
Documentation de l'API (Réf. 30) : Swagger UI et Redoc servis par le backend dans une version
figée (drf-spectacular-sidecar), sans le CDN jsdelivr en @latest.
"""
from django.test import TestCase
from django.urls import reverse

CDN = 'cdn.jsdelivr.net'


class DocumentationApiTests(TestCase):

    def test_swagger_ui_charge_ses_fichiers_depuis_le_backend(self):
        reponse = self.client.get(reverse('swagger-ui'))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, '/static/drf_spectacular_sidecar/swagger-ui-dist/')
        self.assertNotContains(reponse, CDN)

    def test_redoc_charge_ses_fichiers_depuis_le_backend(self):
        reponse = self.client.get(reverse('redoc'))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, '/static/drf_spectacular_sidecar/redoc/')
        self.assertNotContains(reponse, CDN)

    def test_le_schema_openapi_est_servi(self):
        reponse = self.client.get(reverse('schema'))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(b'Hygie Sanitaire API', reponse.content)
