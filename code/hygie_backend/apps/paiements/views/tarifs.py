from rest_framework import generics

from apps.comptes.permissions import LecturePubliqueEcritureAdmin
from apps.paiements.models import Tarif
from apps.paiements.serializers.tarifs import TarifSerializer
from apps.paiements.services import tarifs as service_tarifs


class _TarifBaseView:
    serializer_class = TarifSerializer
    permission_classes = [LecturePubliqueEcritureAdmin]
    # Sert à DjangoModelPermissions pour déduire les permissions *_tarif.
    queryset = Tarif.objects.all()

    def get_queryset(self):
        return service_tarifs.tarifs_visibles(self.request.user)


class TarifListCreateView(_TarifBaseView, generics.ListCreateAPIView):
    """
    GET  /api/paiements/tarifs/ — catalogue public des tarifs actifs (tous les tarifs pour un
                                  administrateur ayant view_tarif), trié par prix
    POST /api/paiements/tarifs/ — créer un tarif (permission add_tarif)
    """
    pagination_class = None


class TarifDetailView(_TarifBaseView, generics.RetrieveUpdateAPIView):
    """
    GET       /api/paiements/tarifs/<pk>/ — public pour un tarif actif
    PUT/PATCH /api/paiements/tarifs/<pk>/ — modifier ou désactiver (actif=false), change_tarif
    Pas de DELETE : un tarif se désactive, il ne s'efface pas (T3).
    """
    http_method_names = ['get', 'put', 'patch', 'head', 'options']
