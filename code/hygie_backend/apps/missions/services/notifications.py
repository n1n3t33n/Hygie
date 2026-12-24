"""
Notifications envoyées par les missions (décision du 24/12/2026 : « Liste + push FCM »).
Appelées par services/missions.py et services/execution.py dans la transaction de l'action.
Textes courts, sans donnée sensible ; `donnees` porte mission_id et reservation_id pour que
le mobile ouvre le bon écran.

Client et Agent ont pour clé primaire leur Utilisateur : reservation.client_id et agent.pk
sont donc les identifiants des destinataires.
"""
from apps.notifications.models import TypeNotification
from apps.notifications.services.notifications import notifier
from apps.reservations.services.notifications import decrire_creneau


def _donnees(mission):
    return {'mission_id': mission.pk, 'reservation_id': mission.reservation_id}


def _nombre_agents(agents):
    nombre = len(agents)
    return f"{nombre} agent affecté" if nombre == 1 else f"{nombre} agents affectés"


def _notifier_client(mission, type_notification, titre, message):
    notifier([mission.reservation.client_id], type_notification, titre, message, _donnees(mission))


def _notifier_agents(mission, agents):
    """Agents nouvellement affectés à la mission."""
    notifier(
        [agent.pk for agent in agents], TypeNotification.MISSION_AFFECTEE, "Nouvelle mission",
        f"Nouvelle mission pour le lavage {decrire_creneau(mission.reservation)}. "
        "Consultez-la pour le lieu et le véhicule.",
        _donnees(mission),
    )


def mission_planifiee(mission, agents):
    """Création : le Client apprend que son lavage est planifié ; les agents, leur affectation."""
    _notifier_client(
        mission, TypeNotification.MISSION_PLANIFIEE, "Lavage planifié",
        f"Votre lavage {decrire_creneau(mission.reservation)} est planifié : "
        f"{_nombre_agents(agents)}.",
    )
    _notifier_agents(mission, agents)


def agents_modifies(mission, anciens_ids, agents):
    """Remplacement des agents : rien si l'équipe est inchangée ; seuls les nouveaux sont prévenus."""
    anciens = set(anciens_ids)
    if anciens == {agent.pk for agent in agents}:
        return
    _notifier_client(
        mission, TypeNotification.MISSION_AGENTS_MODIFIES, "Équipe de lavage modifiée",
        f"L'équipe de votre lavage {decrire_creneau(mission.reservation)} a changé : "
        f"{_nombre_agents(agents)}.",
    )
    _notifier_agents(mission, [agent for agent in agents if agent.pk not in anciens])


def mission_demarree(mission):
    _notifier_client(
        mission, TypeNotification.MISSION_DEMARREE, "Lavage démarré",
        f"Nos agents ont commencé votre lavage {decrire_creneau(mission.reservation)}.",
    )


def mission_terminee(mission):
    _notifier_client(
        mission, TypeNotification.MISSION_TERMINEE, "Lavage terminé",
        f"Votre lavage {decrire_creneau(mission.reservation)} est terminé. Donnez-nous votre "
        "avis en quelques secondes : il nous aide à progresser.",
    )
