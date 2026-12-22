from rest_framework import generics, permissions

from apps.evaluations.models import Avis
from apps.evaluations.permissions import PeutGererAvis
from apps.evaluations.serializers.avis import AvisSerializer
from apps.evaluations.services import avis as service_avis

from .commun import PaginationEvaluations, appliquer_service, filtre_mission


class _AvisBaseView:
    serializer_class = AvisSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererAvis]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Avis.objects.none()
        return service_avis.avis_accessibles(self.request.user)


class AvisListCreateView(_AvisBaseView, generics.ListCreateAPIView):
    """
    GET  /api/evaluations/avis/ — mes avis (Client), ceux de mes missions (Agent), tous
                                  (Administrateur habilité) ; 20 par page, filtre ?mission=
    POST /api/evaluations/avis/ — déposer un avis sur une mission terminée (Client uniquement)
    """
    pagination_class = PaginationEvaluations

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method != 'GET':
            return queryset
        return filtre_mission(queryset, self.request.query_params).order_by('-id_avis')

    def perform_create(self, serializer):
        donnees = serializer.validated_data
        serializer.instance = appliquer_service(
            service_avis.deposer_avis,
            self.request.user.client, donnees['mission'], donnees['note'],
            donnees.get('commentaire', ''),
        )


class AvisDetailView(_AvisBaseView, generics.RetrieveAPIView):
    """GET /api/evaluations/avis/<pk>/ — un avis non visible répond 404."""
