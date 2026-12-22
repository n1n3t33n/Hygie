"""
Fabriques de données pour les tests de l'app evaluations.

Les missions sont créées directement par l'ORM (sans passer par l'API de missions) ; les
photos sont de simples noms de fichier, suffisants pour satisfaire les contraintes CHECK.
"""
import datetime
import itertools

from django.utils import timezone

from apps.comptes.models import Agent
from apps.comptes.models.agent import Role
from apps.evaluations.models import Avis, Signalement
from apps.missions.models import Mission, Realise, Tournee
from apps.reservations.tests.fabriques import (
    _creer_utilisateur, aujourd_hui, creer_reservation,
)

GROUPE_EVALUATIONS = 'Administrateur - Consulter les évaluations'
GROUPE_MODERATION = 'Administrateur - Modérer les avis'
PHOTO = 'missions/photos/test.png'

_compteur = itertools.count(1)


def creer_chef_equipe():
    return Agent.objects.create(
        utilisateur=_creer_utilisateur('chef'), telephone='0500000001', role=Role.CHEF_EQUIPE,
    )


def creer_tournee(chef=None):
    return Tournee.objects.create(
        date_tournee=aujourd_hui(), createur=chef or creer_chef_equipe(),
    )


def creer_mission(client, etat='terminee', tournee=None, agents=()):
    """
    État de la mission : 'planifiee', 'en_cours' ou 'terminee'. Les agents donnés sont
    affectés par la table REALISE.
    """
    maintenant = timezone.now()
    options = {}
    if etat in ('en_cours', 'terminee'):
        options.update(demarree_le=maintenant, photo_avant=PHOTO)
    if etat == 'terminee':
        options.update(terminee_le=maintenant, photo_apres=PHOTO)
    mission = Mission.objects.create(
        reservation=creer_reservation(
            client, date=aujourd_hui() + datetime.timedelta(days=next(_compteur)),
        ),
        tournee=tournee or creer_tournee(), **options,
    )
    for agent in agents:
        Realise.objects.create(agent=agent, mission=mission)
    return mission


def creer_avis(mission, note=4, commentaire='Très bien'):
    return Avis.objects.create(mission=mission, note=note, commentaire=commentaire)


def creer_signalement(mission, type_signalement='client', description='Rayure sur la portière'):
    return Signalement.objects.create(
        mission=mission, type_signalement=type_signalement, description=description,
    )
