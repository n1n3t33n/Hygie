from django.utils.translation import gettext_lazy

from rest_framework.permissions import SAFE_METHODS, BasePermission


class _PeutUtiliserEvaluations(BasePermission):
    """
    Base commune aux avis et aux signalements (décisions provisoires du 22/12/2026) :
      - lecture : Client, Agent, Chef d'équipe (ce qui les concerne, filtré par les services)
                  et Administrateur avec la permission `permission_lecture` ;
      - écriture : rôles listés dans `roles_ecriture` ; jamais l'Administrateur, même
                   superuser, car une évaluation émane d'un client ou d'un agent ;
      - compte sans profil : aucun accès.
    Les méthodes qu'une vue n'expose pas (PUT, DELETE) répondent 405. Les avis sont
    modifiables par PATCH (Client auteur, décision du 22/12/2026) ; le signalement ne l'est pas.
    """
    permission_lecture = ''
    roles_ecriture = ()

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        # Méthode que la vue n'expose pas (PUT, PATCH, DELETE) : 405 pour tous les
        # utilisateurs connectés, plutôt qu'un 403 pour les uns et un 405 pour les autres.
        if not hasattr(view, request.method.lower()):
            return True
        role = utilisateur.get_role()
        if request.method in SAFE_METHODS:
            return role in ('client', 'agent', 'chef_equipe') or (
                role == 'administrateur' and utilisateur.has_perm(self.permission_lecture)
            )
        return role in self.roles_ecriture


class PeutGererAvis(_PeutUtiliserEvaluations):
    """Avis : déposé et modifié par le Client uniquement ; lecture avec evaluations.view_avis pour l'Administrateur."""
    message = gettext_lazy("Vous n'avez pas le droit d'effectuer cette action sur les avis.")
    permission_lecture = 'evaluations.view_avis'
    roles_ecriture = ('client',)


class PeutGererSignalements(_PeutUtiliserEvaluations):
    """Signalement : fait par un Client, un Agent ou un Chef d'équipe ; lecture admin avec evaluations.view_signalement."""
    message = gettext_lazy(
        "Vous n'avez pas le droit d'effectuer cette action sur les signalements."
    )
    permission_lecture = 'evaluations.view_signalement'
    roles_ecriture = ('client', 'agent', 'chef_equipe')


class PeutModererAvis(BasePermission):
    """
    Masquer ou réafficher un avis : Administrateur ayant `evaluations.change_avis` (groupe
    « Administrateur - Modérer les avis », décision du 22/12/2026). Le superuser l'a d'office.
    """
    message = gettext_lazy("Vous n'avez pas le droit de modérer les avis.")

    def has_permission(self, request, view):
        utilisateur = request.user
        return bool(
            utilisateur and utilisateur.is_authenticated
            and utilisateur.get_role() == 'administrateur'
            and utilisateur.has_perm('evaluations.change_avis')
        )
