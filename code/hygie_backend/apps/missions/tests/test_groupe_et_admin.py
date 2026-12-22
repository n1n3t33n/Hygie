"""Groupe « Consulter les missions » (migration 0003) et back-office en lecture seule."""
from django.contrib.admin.sites import site
from django.contrib.auth.models import Group
from django.test import RequestFactory, TestCase

from apps.missions.models import Mission, Realise, Tournee

from .fabriques import GROUPE_MISSIONS, creer_superuser


class GroupeConsulterMissionsTests(TestCase):

    def test_le_groupe_porte_exactement_les_deux_permissions_de_lecture(self):
        groupe = Group.objects.get(name=GROUPE_MISSIONS)
        codes = set(groupe.permissions.values_list('codename', flat=True))
        self.assertEqual(codes, {'view_tournee', 'view_mission'})


class AdminLectureSeuleTests(TestCase):

    def test_ni_ajout_ni_modification_ni_suppression_meme_pour_un_superuser(self):
        requete = RequestFactory().get('/')
        requete.user = creer_superuser()
        for modele in (Mission, Tournee):
            admin_modele = site._registry[modele]
            self.assertFalse(admin_modele.has_add_permission(requete))
            self.assertFalse(admin_modele.has_change_permission(requete))
            self.assertFalse(admin_modele.has_delete_permission(requete))
            self.assertTrue(admin_modele.has_view_permission(requete))
        inline = site._registry[Mission].inlines[0]
        self.assertIs(inline.model, Realise)
        self.assertFalse(inline(Mission, site).has_change_permission(requete))
