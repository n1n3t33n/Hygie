from rest_framework import generics
from rest_framework.permissions import SAFE_METHODS

from apps.comptes.api_erreurs import ConflitMetier
from apps.comptes.models.zone import Zone
from apps.comptes.permissions import PermissionsModeleComplet
from apps.comptes.serializers.zones import ZoneSerializer
from apps.comptes.services import zones as service_zones
from apps.comptes.services.exceptions import ErreurMetier


class LecturePubliqueEcritureAdmin(PermissionsModeleComplet):
    """Lecture ouverte à tous (inscription mobile) ; écriture : add/change/delete_zone."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return super().has_permission(request, view)


class _ZoneBaseView:
    serializer_class = ZoneSerializer
    permission_classes = [LecturePubliqueEcritureAdmin]
    queryset = Zone.objects.all()

    def get_queryset(self):
        return service_zones.lister_zones()


class ZoneListCreateView(_ZoneBaseView, generics.ListCreateAPIView):
    """
    GET  /api/comptes/zones/ — liste publique, triée par nom
    POST /api/comptes/zones/ — créer une zone (permission add_zone)
    """
    pagination_class = None


class ZoneDetailView(_ZoneBaseView, generics.RetrieveUpdateDestroyAPIView):
    """
    GET                 /api/comptes/zones/<pk>/ — public
    PUT/PATCH/DELETE    /api/comptes/zones/<pk>/ — change_zone / delete_zone
    Suppression refusée en 409 si des clients sont rattachés à la zone.
    """

    def perform_destroy(self, instance):
        try:
            service_zones.supprimer_zone(instance)
        except ErreurMetier as erreur:
            raise ConflitMetier(erreur.message)
