"""
Notifications envoyées par les évaluations (décision du 24/12/2026 : « Liste + push FCM »).

Un signalement prévient les Administrateurs actifs qui peuvent le consulter (permission
evaluations.view_signalement, ou superuser) : un Administrateur sans cette permission
recevrait une notification qu'il ne pourrait pas ouvrir. La description n'est jamais
recopiée dans la notification (elle peut contenir des informations personnelles).
"""
from django.utils.functional import lazy
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy

from apps.comptes.models import Utilisateur
from apps.evaluations.models import TypeSignalement
from apps.notifications.models import TypeNotification
from apps.notifications.services.notifications import notifier

PERMISSION_SIGNALEMENTS = 'evaluations.view_signalement'


def administrateurs_a_prevenir():
    """Identifiants des Administrateurs actifs habilités à consulter les signalements."""
    return list(
        Utilisateur.objects.with_perm(
            PERMISSION_SIGNALEMENTS, is_active=True, include_superusers=True,
        ).filter(administrateur__isnull=False).values_list('pk', flat=True)
    )


def _en_minuscules(texte):
    return str(texte).lower()


# Mise en minuscules « paresseuse » : faite dans la langue du destinataire (notifier()).
en_minuscules = lazy(_en_minuscules, str)


def signalement_cree(signalement):
    origine = en_minuscules(TypeSignalement(signalement.type_signalement).label)
    notifier(
        administrateurs_a_prevenir(), TypeNotification.SIGNALEMENT_CREE,
        gettext_lazy("Nouveau signalement"),
        format_lazy(
            gettext_lazy(
                "Nouveau signalement ({origine}) sur la mission n° {mission_id}. Consultez-le "
                "pour y donner suite."
            ),
            origine=origine, mission_id=signalement.mission_id,
        ),
        {'signalement_id': signalement.pk, 'mission_id': signalement.mission_id},
    )
