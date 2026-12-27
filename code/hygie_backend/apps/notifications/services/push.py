"""
Envoi des notifications push par Firebase Cloud Messaging (FCM), avec la bibliothèque
officielle firebase-admin (décision validée du 24/12/2026 : « Liste + push FCM »).

Règles :
  P1 — le push n'est qu'un complément : la notification est déjà enregistrée dans la liste.
       Aucune exception ne remonte à l'appelant ; tout échec est journalisé ;
  P2 — sans identifiants (FCM_FICHIER_IDENTIFIANTS vide), le push est désactivé sans erreur ;
       un fichier d'identifiants illisible ou invalide le désactive aussi (erreur journalisée) ;
  P3 — l'application Firebase est initialisée à la première utilisation, une seule fois ;
  P4 — un jeton que FCM déclare non enregistré (UnregisteredError) ou rattaché à un autre
       projet Firebase (SenderIdMismatchError) est supprimé. Les autres erreurs
       (InvalidArgumentError, quota, panne) peuvent venir du message ou du service : le jeton
       est gardé et l'erreur journalisée.
"""
import logging
import threading
import warnings

import firebase_admin
from django.conf import settings
from firebase_admin import credentials, messaging

from apps.notifications.models import AppareilNotification, Notification

logger = logging.getLogger(__name__)

NOM_APPLICATION_FIREBASE = 'hygie-notifications'
ERREURS_JETON_INVALIDE = (messaging.UnregisteredError, messaging.SenderIdMismatchError)

# État de l'initialisation paresseuse (P3), partagé par les fils d'exécution du processus.
_verrou = threading.Lock()
_etat = {'tentee': False, 'application': None}


def _initialiser(chemin):
    """Crée l'application Firebase ; None (push désactivé) si les identifiants sont refusés."""
    try:
        return firebase_admin.initialize_app(
            credentials.Certificate(chemin), name=NOM_APPLICATION_FIREBASE,
        )
    except (OSError, ValueError):
        logger.exception(
            "Push désactivé : le fichier d'identifiants Firebase (FCM_FICHIER_IDENTIFIANTS) "
            "est introuvable ou invalide."
        )
        return None


def application_firebase():
    """Application Firebase prête à l'envoi, ou None si le push est désactivé (P2, P3)."""
    chemin = settings.FCM_FICHIER_IDENTIFIANTS
    if not chemin:
        return None
    with _verrou:
        if not _etat['tentee']:
            _etat['tentee'] = True
            _etat['application'] = _initialiser(chemin)
    return _etat['application']


def reinitialiser():
    """Oublie l'initialisation (utile aux tests et après un changement d'identifiants)."""
    with _verrou:
        if _etat['application'] is not None:
            firebase_admin.delete_app(_etat['application'])
        _etat.update(tentee=False, application=None)


def donnees_push(notification):
    """Charge utile « data » : FCM n'accepte que des chaînes de caractères."""
    return {
        **{str(cle): str(valeur) for cle, valeur in notification.donnees.items()},
        'type': notification.type,
        'notification_id': str(notification.pk),
    }


def _message(notification, jetons):
    with warnings.catch_warnings():
        # firebase-admin 7.7 marque `tokens` comme déprécié au profit des identifiants
        # d'installation (`fids`). L'application mobile remet un jeton d'enregistrement
        # FCM : on l'envoie donc dans `tokens`. Seule cette fonction change le jour où
        # le mobile remettra un identifiant d'installation.
        warnings.simplefilter('ignore', DeprecationWarning)
        return messaging.MulticastMessage(
            tokens=jetons,
            notification=messaging.Notification(title=notification.titre, body=notification.message),
            data=donnees_push(notification),
        )


def _traiter_reponse(jetons, reponse):
    """P4 : supprime les jetons invalides ; journalise les autres échecs."""
    resultats = list(zip(jetons, reponse.responses))
    invalides = [jeton for jeton, r in resultats if isinstance(r.exception, ERREURS_JETON_INVALIDE)]
    if invalides:
        AppareilNotification.objects.filter(jeton__in=invalides).delete()
        logger.info("%d jeton(s) push invalide(s) supprimé(s).", len(invalides))
    for _, resultat in resultats:
        if resultat.exception is not None and not isinstance(resultat.exception, ERREURS_JETON_INVALIDE):
            logger.warning("Envoi push en échec : %s", resultat.exception)


def _jetons_par_destinataire(ids_destinataires):
    jetons = {}
    appareils = AppareilNotification.objects.filter(utilisateur_id__in=ids_destinataires)
    for utilisateur_id, jeton in appareils.values_list('utilisateur_id', 'jeton').order_by('pk'):
        jetons.setdefault(utilisateur_id, []).append(jeton)
    return jetons


def _envoyer(application, notification, jetons):
    reponse = messaging.send_each_for_multicast(_message(notification, jetons), app=application)
    _traiter_reponse(jetons, reponse)


def pousser_notifications(ids_notifications):
    """
    Envoie en push les notifications données (appelée après validation de la transaction).
    Ne lève jamais d'exception (P1) : une notification en échec n'empêche pas les autres.
    """
    try:
        application = application_firebase()
        if application is None:
            return
        notifications = list(Notification.objects.filter(pk__in=ids_notifications).order_by('pk'))
        jetons = _jetons_par_destinataire({n.destinataire_id for n in notifications})
    except Exception:  # P1 : le push ne doit jamais remonter d'erreur.
        logger.exception("Préparation des notifications push impossible.")
        return
    for notification in notifications:
        if not jetons.get(notification.destinataire_id):
            continue
        try:
            _envoyer(application, notification, jetons[notification.destinataire_id])
        except Exception:  # P1 : idem, notification par notification.
            logger.exception("Envoi push de la notification %s impossible.", notification.pk)
