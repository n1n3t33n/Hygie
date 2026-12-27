"""
Notifications envoyées par les missions (décision du 24/12/2026 : « Liste + push FCM »).
Appelées par services/missions.py et services/execution.py dans la transaction de l'action.
Textes courts, sans donnée sensible ; `donnees` porte mission_id et reservation_id pour que
le mobile ouvre le bon écran.

Client et Agent ont pour clé primaire leur Utilisateur : reservation.client_id et agent.pk
sont donc les identifiants des destinataires.
"""
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy, ngettext_lazy

from apps.notifications.models import TypeNotification
from apps.notifications.services.notifications import notifier
from apps.reservations.services.notifications import decrire_creneau

# Textes « paresseux » : rédigés dans la langue de chaque destinataire par notifier().


def _donnees(mission):
    return {'mission_id': mission.pk, 'reservation_id': mission.reservation_id}


def _nombre_agents(agents):
    nombre = len(agents)
    return format_lazy(
        ngettext_lazy("{nombre} agent affecté", "{nombre} agents affectés", nombre), nombre=nombre,
    )


def _notifier_client(mission, type_notification, titre, message):
    notifier([mission.reservation.client_id], type_notification, titre, message, _donnees(mission))


def _notifier_agents(mission, agents):
    """Agents nouvellement affectés à la mission."""
    notifier(
        [agent.pk for agent in agents], TypeNotification.MISSION_AFFECTEE,
        gettext_lazy("Nouvelle mission"),
        format_lazy(
            gettext_lazy(
                "Nouvelle mission pour le lavage {quand}. Consultez-la pour le lieu et le "
                "véhicule."
            ),
            quand=decrire_creneau(mission.reservation),
        ),
        _donnees(mission),
    )


def mission_planifiee(mission, agents):
    """Création : le Client apprend que son lavage est planifié ; les agents, leur affectation."""
    _notifier_client(
        mission, TypeNotification.MISSION_PLANIFIEE, gettext_lazy("Lavage planifié"),
        format_lazy(
            gettext_lazy("Votre lavage {quand} est planifié : {agents}."),
            quand=decrire_creneau(mission.reservation), agents=_nombre_agents(agents),
        ),
    )
    _notifier_agents(mission, agents)


def agents_modifies(mission, anciens_ids, agents):
    """Remplacement des agents : rien si l'équipe est inchangée ; seuls les nouveaux sont prévenus."""
    anciens = set(anciens_ids)
    if anciens == {agent.pk for agent in agents}:
        return
    _notifier_client(
        mission, TypeNotification.MISSION_AGENTS_MODIFIES,
        gettext_lazy("Équipe de lavage modifiée"),
        format_lazy(
            gettext_lazy("L'équipe de votre lavage {quand} a changé : {agents}."),
            quand=decrire_creneau(mission.reservation), agents=_nombre_agents(agents),
        ),
    )
    _notifier_agents(mission, [agent for agent in agents if agent.pk not in anciens])


def mission_demarree(mission):
    _notifier_client(
        mission, TypeNotification.MISSION_DEMARREE, gettext_lazy("Lavage démarré"),
        format_lazy(
            gettext_lazy("Nos agents ont commencé votre lavage {quand}."),
            quand=decrire_creneau(mission.reservation),
        ),
    )


def mission_terminee(mission):
    _notifier_client(
        mission, TypeNotification.MISSION_TERMINEE, gettext_lazy("Lavage terminé"),
        format_lazy(
            gettext_lazy(
                "Votre lavage {quand} est terminé. Donnez-nous votre avis en quelques secondes : "
                "il nous aide à progresser."
            ),
            quand=decrire_creneau(mission.reservation),
        ),
    )
