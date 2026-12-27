from django.utils.translation import gettext_lazy

from rest_framework.permissions import BasePermission


class PeutGererMissions(BasePermission):
    """
    Accès à l'API Missions (décisions provisoires du 22/12/2026). Chaque vue déclare son
    action dans `action_mission` :
      - consulter_tournees : Chef d'équipe (les siennes) ; Administrateur avec view_tournee ;
      - creer_tournee      : Chef d'équipe uniquement (M1) ;
      - consulter_missions : Client, Agent laveur, Chef d'équipe (chacun selon ce qu'il voit,
                             filtré par services.missions.missions_accessibles) ;
                             Administrateur avec view_mission ;
      - organiser          : Chef d'équipe (créer une mission, modifier ses agents) ;
      - executer           : Agent laveur ou Chef d'équipe (démarrer, terminer) ;
      - planifier          : Chef d'équipe ; Administrateur avec reservations.view_reservation ;
      - consulter_agents   : Chef d'équipe ; Administrateur avec comptes.view_agent (liste des
                             agents actifs pour choisir les agents d'une mission).
    Les permissions de l'Administrateur viennent du groupe « Administrateur - Consulter les
    missions » ; le superuser les a d'office. L'Administrateur reste en lecture seule.
    Client / compte sans profil : aucun accès hors consultation de ses missions (Client).
    """
    message = gettext_lazy("Vous n'avez pas le droit d'effectuer cette action sur les missions.")

    PERMISSION_ADMIN = {
        'consulter_tournees': 'missions.view_tournee',
        'consulter_missions': 'missions.view_mission',
        'planifier': 'reservations.view_reservation',
        'consulter_agents': 'comptes.view_agent',
    }
    ROLES = {
        'consulter_tournees': {'chef_equipe'},
        'creer_tournee': {'chef_equipe'},
        'consulter_missions': {'client', 'agent', 'chef_equipe'},
        'organiser': {'chef_equipe'},
        'executer': {'agent', 'chef_equipe'},
        'planifier': {'chef_equipe'},
        'consulter_agents': {'chef_equipe'},
    }

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        action = getattr(view, 'action_mission', None)
        if action not in self.ROLES:
            return False
        role = utilisateur.get_role()
        if role in self.ROLES[action]:
            return True
        permission = self.PERMISSION_ADMIN.get(action)
        return (
            role == 'administrateur'
            and permission is not None
            and utilisateur.has_perm(permission)
        )
