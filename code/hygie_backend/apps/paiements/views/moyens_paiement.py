from rest_framework import generics

from apps.comptes.permissions import LecturePubliqueEcritureAdmin
from apps.paiements.models import MoyenPaiement
from apps.paiements.serializers.moyens_paiement import MoyenPaiementSerializer
from apps.paiements.services import moyens_paiement as service_moyens


class _MoyenPaiementBaseView:
    serializer_class = MoyenPaiementSerializer
    permission_classes = [LecturePubliqueEcritureAdmin]
    # Sert à DjangoModelPermissions pour déduire les permissions *_moyenpaiement.
    queryset = MoyenPaiement.objects.all()

    def get_queryset(self):
        return service_moyens.moyens_visibles(self.request.user)


class MoyenPaiementListCreateView(_MoyenPaiementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/paiements/moyens-paiement/ — moyens actifs, publics (tous pour un administrateur
                                           ayant view_moyenpaiement), par ordre puis nom
    POST /api/paiements/moyens-paiement/ — ajouter un moyen (permission add_moyenpaiement)
    """
    pagination_class = None


class MoyenPaiementDetailView(_MoyenPaiementBaseView, generics.RetrieveUpdateAPIView):
    """
    GET       /api/paiements/moyens-paiement/<pk>/ — public pour un moyen actif
    PUT/PATCH /api/paiements/moyens-paiement/<pk>/ — renommer, réordonner, désactiver
    Pas de DELETE : un moyen se désactive (MP3).
    """
    http_method_names = ['get', 'put', 'patch', 'head', 'options']
