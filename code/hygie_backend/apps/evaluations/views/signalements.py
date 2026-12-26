from django.utils.translation import gettext

from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError

from apps.evaluations.models import Signalement, TypeSignalement
from apps.evaluations.permissions import PeutGererSignalements
from apps.evaluations.serializers.signalements import SignalementSerializer
from apps.evaluations.services import signalements as service_signalements

from .commun import PaginationEvaluations, appliquer_service, filtre_mission


class _SignalementBaseView:
    serializer_class = SignalementSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererSignalements]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Signalement.objects.none()
        return service_signalements.signalements_accessibles(self.request.user)


class SignalementListCreateView(_SignalementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/evaluations/signalements/ — ceux qui me concernent ou tous (Administrateur
                                          habilité) ; 20 par page, filtres ?mission= et ?type=
    POST /api/evaluations/signalements/ — signaler une anomalie ; le type est déduit de l'auteur
    """
    pagination_class = PaginationEvaluations

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method != 'GET':
            return queryset
        queryset = filtre_mission(queryset, self.request.query_params)
        type_signalement = self.request.query_params.get('type')
        if type_signalement:
            if type_signalement not in TypeSignalement.values:
                raise ValidationError({
                    'type': [gettext(
                        "Valeur invalide. Valeurs possibles : {valeurs}."
                    ).format(valeurs=', '.join(TypeSignalement.values))]
                })
            queryset = queryset.filter(type_signalement=type_signalement)
        return queryset.order_by('-id_signalement')

    def perform_create(self, serializer):
        donnees = serializer.validated_data
        serializer.instance = appliquer_service(
            service_signalements.creer_signalement,
            self.request.user, donnees['mission'], donnees['description'],
        )


class SignalementDetailView(_SignalementBaseView, generics.RetrieveAPIView):
    """GET /api/evaluations/signalements/<pk>/ — un signalement non visible répond 404."""
