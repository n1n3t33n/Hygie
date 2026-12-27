from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, permissions
from rest_framework.response import Response

from apps.evaluations.models import Avis
from apps.evaluations.permissions import PeutGererAvis, PeutModererAvis
from apps.evaluations.serializers.avis import (
    AvisModificationSerializer, AvisSerializer, MasquageAvisSerializer,
)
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


class AvisDetailView(_AvisBaseView, mixins.RetrieveModelMixin, generics.GenericAPIView):
    """
    GET   /api/evaluations/avis/<pk>/ — un avis non visible répond 404.
    PATCH /api/evaluations/avis/<pk>/ — le Client auteur modifie `note` et `commentaire`
          pendant 48 h (409 ensuite ou si l'avis est masqué). PUT et DELETE : 405.
    """

    def get(self, request, *args, **kwargs):
        return self.retrieve(request, *args, **kwargs)

    @extend_schema(request=AvisModificationSerializer, responses=AvisSerializer)
    def patch(self, request, *args, **kwargs):
        avis = self.get_object()
        corps = AvisModificationSerializer(data=request.data)
        corps.is_valid(raise_exception=True)
        avis = appliquer_service(
            service_avis.modifier_avis, request.user.client, avis, **corps.validated_data,
        )
        return Response(self.get_serializer(avis).data)


class _ModerationAvisBaseView(generics.GenericAPIView):
    """Base des actions de modération : Administrateur habilité (PeutModererAvis)."""
    serializer_class = AvisSerializer
    permission_classes = [permissions.IsAuthenticated, PeutModererAvis]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Avis.objects.none()
        return Avis.objects.all()


class AvisMasquerView(_ModerationAvisBaseView):
    """POST /api/evaluations/avis/<pk>/masquer/ — corps facultatif {"motif": "..."}."""

    @extend_schema(request=MasquageAvisSerializer, responses=AvisSerializer)
    def post(self, request, pk):
        avis = get_object_or_404(self.get_queryset(), pk=pk)
        corps = MasquageAvisSerializer(data=request.data)
        corps.is_valid(raise_exception=True)
        avis = appliquer_service(
            service_avis.masquer_avis, avis, corps.validated_data.get('motif'),
        )
        return Response(self.get_serializer(avis).data)


class AvisAfficherView(_ModerationAvisBaseView):
    """POST /api/evaluations/avis/<pk>/afficher/ — réaffiche un avis masqué."""

    @extend_schema(request=None, responses=AvisSerializer)
    def post(self, request, pk):
        avis = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(self.get_serializer(service_avis.afficher_avis(avis)).data)
