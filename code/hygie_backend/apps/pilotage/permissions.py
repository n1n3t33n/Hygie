from django.utils.translation import gettext_lazy

from rest_framework.permissions import BasePermission

PERMISSION_STATISTIQUES = 'comptes.voir_statistiques'


class PeutConsulterStatistiques(BasePermission):
    """
    Statistiques : Administrateur avec la capacité comptes.voir_statistiques (groupe
    « Administrateur - Consulter les statistiques », comptes/0006) ; le superuser l'a d'office.
    Tout autre rôle : 403 ; anonyme : 401.
    """
    message = gettext_lazy("Vous n'avez pas le droit de consulter les statistiques.")

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        return (
            utilisateur.get_role() == 'administrateur'
            and utilisateur.has_perm(PERMISSION_STATISTIQUES)
        )
