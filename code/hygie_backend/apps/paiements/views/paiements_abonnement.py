from django.utils.translation import gettext

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from apps.paiements.models import PaiementAbonnement
from apps.paiements.permissions import PeutGererPaiementsAbonnement
from apps.paiements.serializers.paiements_abonnement import PaiementAbonnementSerializer
from apps.paiements.services import paiements_abonnement as service_paiements_abonnement


class PaginationPaiementsAbonnement(PageNumberPagination):
    page_size = 20


class _PaiementAbonnementBaseView:
    serializer_class = PaiementAbonnementSerializer
    permission_classes = [PeutGererPaiementsAbonnement]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return PaiementAbonnement.objects.none()
        return service_paiements_abonnement.paiements_abonnement_accessibles(self.request.user)


class PaiementAbonnementListCreateView(_PaiementAbonnementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/paiements/paiements-abonnement/ — paiements de mes abonnements (Client) ou tous
                                                (Administrateur habilité), 20 par page, filtre
                                                facultatif ?abonnement=<id>
    POST /api/paiements/paiements-abonnement/ — enregistrer le paiement d'un mois d'abonnement
                                                (Administrateur habilité) ; le premier paiement
                                                d'un mois confirme ses lavages compris
    """
    pagination_class = PaginationPaiementsAbonnement

    def get_queryset(self):
        queryset = super().get_queryset()
        abonnement = self.request.query_params.get('abonnement')
        if abonnement is not None:
            if not abonnement.isdigit():
                raise ValidationError({'abonnement': [gettext(
                    "Identifiant d'abonnement invalide."
                )]})
            queryset = queryset.filter(abonnement_id=int(abonnement))
        return queryset.order_by('-date_paiement', '-id_paiement_abonnement')


class PaiementAbonnementDetailView(_PaiementAbonnementBaseView, generics.RetrieveAPIView):
    """GET /api/paiements/paiements-abonnement/<pk>/ — celui d'un autre client répond 404."""
