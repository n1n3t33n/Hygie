from django.utils.translation import gettext_lazy

from rest_framework.permissions import BasePermission

ROLES_NOTIFIES = ('client', 'agent', 'chef_equipe', 'administrateur')


class PeutUtiliserNotifications(BasePermission):
    """
    Tout utilisateur connecté qui a un profil (Client, Agent, Chef d'équipe, Administrateur)
    gère SES notifications et SES appareils ; le filtrage par propriétaire est fait par les
    services (une notification d'un autre répond 404). Compte sans profil : aucun accès.
    """
    message = gettext_lazy("Vous n'avez pas accès aux notifications.")

    def has_permission(self, request, view):
        utilisateur = request.user
        return bool(
            utilisateur and utilisateur.is_authenticated
            and utilisateur.get_role() in ROLES_NOTIFIES
        )
