from django.utils.translation import gettext_lazy

from rest_framework.permissions import SAFE_METHODS, BasePermission


class _PermissionHistoriqueFinancier(BasePermission):
    """
    Accès commun aux API de l'historique financier (paiements, remboursements, paiements
    d'abonnement) :
      - Client         : lecture seule de ce qui le concerne (filtrage par le service de
                         chaque ressource) ;
      - Administrateur : lecture avec `perm_lecture`, enregistrement avec `perm_ajout` (groupe
                         « Administrateur - Gérer les paiements ») — le superuser les a d'office ;
      - Agent / Chef d'équipe / compte sans profil : aucun accès.
    Ni modification ni suppression : un mouvement d'argent fait partie de l'historique.
    """
    perm_lecture = None
    perm_ajout = None

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        role = utilisateur.get_role()
        if request.method in SAFE_METHODS:
            return role == 'client' or (
                role == 'administrateur' and utilisateur.has_perm(self.perm_lecture)
            )
        return role == 'administrateur' and utilisateur.has_perm(self.perm_ajout)


class PeutGererPaiements(_PermissionHistoriqueFinancier):
    """API Paiement (décision du 22/12/2026, provisoire) : view_paiement, add_paiement."""
    message = gettext_lazy("Vous n'avez pas le droit d'effectuer cette action sur les paiements.")
    perm_lecture = 'paiements.view_paiement'
    perm_ajout = 'paiements.add_paiement'


class PeutGererRemboursements(_PermissionHistoriqueFinancier):
    """
    API Remboursement (décision du 22/12/2026, validée par le propriétaire du projet) :
    view_remboursement, add_remboursement.
    """
    message = gettext_lazy(
        "Vous n'avez pas le droit d'effectuer cette action sur les remboursements."
    )
    perm_lecture = 'paiements.view_remboursement'
    perm_ajout = 'paiements.add_remboursement'


class PeutGererPaiementsAbonnement(_PermissionHistoriqueFinancier):
    """
    API PaiementAbonnement (décision du 26/12/2026, validée) : le Client lit les paiements de
    ses abonnements ; view_paiementabonnement, add_paiementabonnement pour l'Administrateur.
    """
    message = gettext_lazy(
        "Vous n'avez pas le droit d'effectuer cette action sur les paiements d'abonnement."
    )
    perm_lecture = 'paiements.view_paiementabonnement'
    perm_ajout = 'paiements.add_paiementabonnement'
