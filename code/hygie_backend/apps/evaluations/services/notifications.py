"""
Notifications envoyées par les évaluations (décision du 24/12/2026 : « Liste + push FCM »).

Un signalement prévient les Administrateurs actifs qui peuvent le consulter (permission
evaluations.view_signalement, ou superuser) : un Administrateur sans cette permission
recevrait une notification qu'il ne pourrait pas ouvrir. La description n'est jamais
recopiée dans la notification (elle peut contenir des informations personnelles).
"""
from apps.comptes.models import Utilisateur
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


def signalement_cree(signalement):
    origine = signalement.get_type_signalement_display().lower()
    notifier(
        administrateurs_a_prevenir(), TypeNotification.SIGNALEMENT_CREE, "Nouveau signalement",
        f"Nouveau signalement ({origine}) sur la mission n° {signalement.mission_id}. "
        "Consultez-le pour y donner suite.",
        {'signalement_id': signalement.pk, 'mission_id': signalement.mission_id},
    )
