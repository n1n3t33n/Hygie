"""
Fabriques de données pour les tests de l'app missions.

Les objets sont créés directement par l'ORM (sans passer par les services) : chaque test
prépare ainsi un état précis. Les fabriques de comptes et de réservations sont celles de
l'app reservations.
"""
import io
import shutil
import tempfile

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from apps.comptes.models import Agent
from apps.comptes.models.agent import Role
from apps.missions.models import Mission, Realise, Tournee
from apps.reservations.models import Creneau, StatutReservation
from apps.reservations.tests.fabriques import (  # noqa: F401  (réexportées pour les tests)
    MOT_DE_PASSE, _creer_utilisateur, aujourd_hui, creer_administrateur, creer_agent,
    creer_client, creer_reservation, creer_superuser, creer_vehicule, creer_zone, dans,
)

GROUPE_MISSIONS = 'Administrateur - Consulter les missions'
GROUPE_RESERVATIONS = 'Administrateur - Gérer les réservations'


def creer_chef():
    """Agent au rôle « chef d'équipe » (get_role() renvoie alors 'chef_equipe')."""
    return Agent.objects.create(
        utilisateur=_creer_utilisateur('chef'), telephone='0500000001', role=Role.CHEF_EQUIPE,
    )


def creer_tournee(chef, date=None):
    return Tournee.objects.create(
        createur=chef, date_tournee=date if date is not None else dans(2),
    )


def creer_mission(tournee, agents, reservation=None, **autres):
    """Mission d'une tournée ; la réservation, si absente, est confirmée à la date de la tournée."""
    if reservation is None:
        reservation = creer_reservation(
            creer_client(), date=tournee.date_tournee, statut=StatutReservation.CONFIRMEE,
        )
    mission = Mission.objects.create(reservation=reservation, tournee=tournee, **autres)
    Realise.objects.bulk_create([Realise(agent=a, mission=mission) for a in agents])
    return mission


def reservation_confirmee(date=None, creneau=Creneau.MATIN, client=None, **autres):
    return creer_reservation(
        client or creer_client(), date=date if date is not None else dans(2),
        creneau=creneau, statut=StatutReservation.CONFIRMEE, **autres,
    )


def groupes_missions():
    return Group.objects.filter(name=GROUPE_MISSIONS)


def creer_png(nom='photo.png', taille=(8, 8)):
    """Vrai petit PNG généré avec Pillow."""
    tampon = io.BytesIO()
    Image.new('RGB', taille, (200, 30, 30)).save(tampon, format='PNG')
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type='image/png')


def creer_png_lourd(octets, nom='lourde.png'):
    """PNG valide complété jusqu'à la taille demandée (octets après la fin de l'image)."""
    brut = creer_png(nom).read()
    contenu = brut + b'\0' * (octets - len(brut))
    return SimpleUploadedFile(nom, contenu, content_type='image/png')


class StockageTemporaireMixin:
    """Isole les photos dans un dossier temporaire supprimé en fin de classe."""

    @classmethod
    def setUpClass(cls):
        cls._dossier_medias = tempfile.mkdtemp()
        cls._surcharge = override_settings(MEDIA_ROOT=cls._dossier_medias)
        cls._surcharge.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._surcharge.disable()
        shutil.rmtree(cls._dossier_medias, ignore_errors=True)
