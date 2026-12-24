"""
Fabriques de données pour les tests de l'app notifications. Elles n'utilisent que l'app
comptes, comme l'app elle-même (aucune dépendance vers reservations ou missions).
"""
import itertools
import secrets

from apps.comptes.models import Administrateur, Agent, Client, Utilisateur, Zone
from apps.comptes.models.zone import TypeZone
from apps.notifications.models import AppareilNotification, Notification, TypeNotification

# Mot de passe aléatoire par exécution : aucun secret écrit en dur dans le dépôt.
MOT_DE_PASSE = f'Test-{secrets.token_hex(8)}-A1'

_compteur = itertools.count(1)


def _creer_utilisateur(prefixe):
    numero = next(_compteur)
    return Utilisateur.objects.create_user(username=f'{prefixe}{numero}', password=MOT_DE_PASSE)


def creer_client():
    zone = Zone.objects.create(nom=f'Zone {next(_compteur)}', type_zone=TypeZone.QUARTIER_OUVERT)
    return Client.objects.create(
        utilisateur=_creer_utilisateur('client'), telephone='0700000000', zone=zone,
    ).utilisateur


def creer_agent():
    return Agent.objects.create(
        utilisateur=_creer_utilisateur('agent'), telephone='0500000000',
    ).utilisateur


def creer_administrateur():
    return Administrateur.objects.create(utilisateur=_creer_utilisateur('admin')).utilisateur


def creer_notification(destinataire, lue_le=None, type_notification=TypeNotification.RESERVATION_CONFIRMEE):
    return Notification.objects.create(
        destinataire=destinataire, type=type_notification, titre='Réservation confirmée',
        message='Votre lavage est confirmé.', donnees={'reservation_id': 1}, lue_le=lue_le,
    )


def creer_appareil(utilisateur, jeton=None, plateforme='android'):
    return AppareilNotification.objects.create(
        utilisateur=utilisateur, jeton=jeton or f'jeton-{next(_compteur)}', plateforme=plateforme,
    )
