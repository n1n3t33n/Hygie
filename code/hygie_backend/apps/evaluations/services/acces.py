"""
Périmètre de visibilité commun aux avis et aux signalements (décisions provisoires du
22/12/2026) : on ne voit une évaluation que si l'on est concerné par sa mission.

  - Client                      : les missions de ses propres réservations ;
  - Agent laveur / Chef d'équipe : les missions où il est affecté (REALISE) et celles des
                                   tournées qu'il a créées ;
  - Administrateur              : pas de périmètre propre, il passe par sa permission Django.
"""
from django.db.models import Q

from apps.missions.models import Mission

ROLES_AGENTS = ('agent', 'chef_equipe')


def missions_concernees(utilisateur):
    """Missions qui concernent l'utilisateur ; aucune pour tout autre profil."""
    role = utilisateur.get_role()
    if role == 'client':
        return Mission.objects.filter(reservation__client=utilisateur.client)
    if role in ROLES_AGENTS:
        agent = utilisateur.agent
        concernees = Mission.objects.filter(Q(agents=agent) | Q(tournee__createur=agent))
        # La jointure sur les agents peut dupliquer une mission : on repasse par ses
        # identifiants pour obtenir un jeu de résultats sans doublon.
        return Mission.objects.filter(pk__in=concernees.values('pk'))
    return Mission.objects.none()


def evaluations_accessibles(utilisateur, queryset, permission_admin):
    """
    Restreint `queryset` (Avis ou Signalement, tous deux reliés à `mission`) à ce que
    l'utilisateur a le droit de voir. L'Administrateur voit tout avec `permission_admin`.
    """
    if utilisateur.get_role() == 'administrateur':
        return queryset if utilisateur.has_perm(permission_admin) else queryset.none()
    return queryset.filter(mission__in=missions_concernees(utilisateur).values('pk'))
