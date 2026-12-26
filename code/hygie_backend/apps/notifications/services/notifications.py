"""
Règles de gestion des notifications dans l'application (décision validée du 24/12/2026).

  N1 — `notifier` est appelé par les services métier, DANS leur transaction : si l'action
       est annulée, ses notifications le sont aussi. Le push part seulement APRÈS la
       validation de la transaction (transaction.on_commit), voir services/push.py ;
  N2 — une notification qui ne peut pas être enregistrée (erreur de base) ne fait jamais
       échouer l'action métier : l'erreur est journalisée et l'action continue ;
  N3 — un utilisateur ne voit et ne modifie que ses propres notifications ;
  N4 — marquer comme lue est sans effet sur une notification déjà lue (sa date est gardée) ;
  N5 — titre et message sont rédigés dans la langue préférée de chaque destinataire
       (Utilisateur.langue, comptes/services/langues.py L2) : les appelants passent des
       textes « paresseux » (gettext_lazy, format_lazy), traduits ici.
"""
import logging
from functools import partial

from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils import translation

from apps.comptes.models import Utilisateur
from apps.notifications.models import Notification, TypeNotification
from apps.notifications.models.notification import LONGUEUR_MAX_TITRE

from . import push

logger = logging.getLogger(__name__)


def _identifiants(destinataires):
    """Identifiants d'utilisateur sans doublon ; accepte des utilisateurs ou des identifiants."""
    return list(dict.fromkeys(getattr(d, 'pk', d) for d in destinataires if d is not None))


def _verifier_contenu(type_notification, titre):
    """Erreurs de programmation : elles doivent apparaître dans les tests, pas en production."""
    if type_notification not in TypeNotification.values:
        raise ValueError(f"Type de notification inconnu : {type_notification}")
    if not titre or len(titre) > LONGUEUR_MAX_TITRE:
        raise ValueError(f"Le titre doit faire de 1 à {LONGUEUR_MAX_TITRE} caractères.")


def _textes_par_langue(ids_destinataires, type_notification, titre, message):
    """N5 : {identifiant: (titre, message)} rédigés dans la langue de chaque destinataire."""
    langues = dict(
        Utilisateur.objects.filter(pk__in=ids_destinataires).values_list('pk', 'langue')
    )
    textes = {}
    for langue in set(langues.values()) | {translation.get_language()}:
        with translation.override(langue):
            textes[langue] = (str(titre), str(message))
            _verifier_contenu(type_notification, textes[langue][0])
    par_defaut = textes[translation.get_language()]
    return {i: textes.get(langues.get(i), par_defaut) for i in ids_destinataires}


def notifier(destinataires, type_notification, titre, message, donnees=None):
    """
    N1 et N2 : crée une notification par destinataire puis programme leur push après la
    validation de la transaction. Retourne les notifications créées (liste vide en cas d'échec).
    """
    _verifier_contenu(type_notification, None if titre is None else str(titre))
    ids_destinataires = _identifiants(destinataires)
    if not ids_destinataires:
        return []
    try:
        # Savepoint : un échec d'écriture laisse la transaction de l'action utilisable.
        with transaction.atomic():
            textes = _textes_par_langue(ids_destinataires, type_notification, titre, message)
            creees = Notification.objects.bulk_create([
                Notification(
                    destinataire_id=identifiant, type=type_notification,
                    titre=textes[identifiant][0], message=textes[identifiant][1],
                    donnees=dict(donnees or {}),
                )
                for identifiant in ids_destinataires
            ])
    except DatabaseError:
        logger.exception("Notifications « %s » non enregistrées.", type_notification)
        return []
    transaction.on_commit(partial(push.pousser_notifications, [n.pk for n in creees]))
    return creees


def notifications_de(utilisateur, *, non_lues=False):
    """N3 : notifications de l'utilisateur, les plus récentes d'abord ; filtre « non lues »."""
    queryset = Notification.objects.filter(destinataire=utilisateur)
    if non_lues:
        queryset = queryset.filter(lue_le__isnull=True)
    return queryset.order_by('-cree_le', '-pk')


def nombre_non_lues(utilisateur):
    return notifications_de(utilisateur, non_lues=True).count()


def marquer_comme_lue(notification):
    """N4 : renseigne la date de lecture si la notification n'est pas encore lue."""
    if notification.lue_le is None:
        notification.lue_le = timezone.now()
        notification.save(update_fields=['lue_le'])
    return notification


def tout_marquer_comme_lu(utilisateur):
    """Marque comme lues toutes les notifications non lues ; retourne leur nombre."""
    return notifications_de(utilisateur, non_lues=True).update(lue_le=timezone.now())
