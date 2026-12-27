from unfold.sites import UnfoldAdminSite

from apps.back_office.services import acces


class SiteBackOffice(UnfoldAdminSite):
    """Site d'administration Unfold dont l'entrée suit la règle B1 (services/acces.py)."""

    def has_permission(self, request):
        return acces.peut_entrer(request.user)
