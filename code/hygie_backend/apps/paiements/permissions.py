from rest_framework.permissions import SAFE_METHODS, BasePermission


class PeutGererPaiements(BasePermission):
    """
    Accès à l'API Paiement (décision du 22/12/2026, provisoire) :
      - Client         : lecture seule des paiements de ses réservations (filtrage par
                         services.paiements.paiements_accessibles) ;
      - Administrateur : lecture avec view_paiement, enregistrement avec add_paiement (groupe
                         « Administrateur - Gérer les paiements ») — le superuser les a d'office ;
      - Agent / Chef d'équipe / compte sans profil : aucun accès.
    Ni modification ni suppression : un paiement reçu fait partie de l'historique financier.
    """
    message = "Vous n'avez pas le droit d'effectuer cette action sur les paiements."

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        role = utilisateur.get_role()
        if request.method in SAFE_METHODS:
            return role == 'client' or (
                role == 'administrateur' and utilisateur.has_perm('paiements.view_paiement')
            )
        return role == 'administrateur' and utilisateur.has_perm('paiements.add_paiement')


class PeutGererRemboursements(BasePermission):
    """
    Accès à l'API Remboursement (décision du 22/12/2026, validée par le propriétaire du projet) :
      - Client         : lecture seule des remboursements de ses paiements (filtrage par
                         services.remboursements.remboursements_accessibles) ;
      - Administrateur : lecture avec view_remboursement, enregistrement avec add_remboursement
                         (groupe « Administrateur - Gérer les paiements ») ;
      - Agent / Chef d'équipe / compte sans profil : aucun accès.
    Ni modification ni suppression : un remboursement fait partie de l'historique financier.
    """
    message = "Vous n'avez pas le droit d'effectuer cette action sur les remboursements."

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        role = utilisateur.get_role()
        if request.method in SAFE_METHODS:
            return role == 'client' or (
                role == 'administrateur' and utilisateur.has_perm('paiements.view_remboursement')
            )
        return role == 'administrateur' and utilisateur.has_perm('paiements.add_remboursement')
