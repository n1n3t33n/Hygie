from django.utils.translation import gettext

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from apps.paiements.models import Paiement
from apps.paiements.permissions import PeutGererPaiements
from apps.paiements.serializers.paiements import PaiementSerializer
from apps.paiements.services import paiements as service_paiements


class PaginationPaiements(PageNumberPagination):
    page_size = 20


class _PaiementBaseView:
    serializer_class = PaiementSerializer
    permission_classes = [PeutGererPaiements]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Paiement.objects.none()
        return service_paiements.paiements_accessibles(self.request.user).select_related('reservation')


class PaiementListCreateView(_PaiementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/paiements/paiements/ — paiements de mes réservations (Client) ou tous
                                     (Administrateur habilité), 20 par page,
                                     filtre facultatif ?reservation=<id>
    POST /api/paiements/paiements/ — enregistrer un paiement reçu (Administrateur habilité) ;
                                     confirme la réservation si elle était en attente
    """
    pagination_class = PaginationPaiements

    def get_queryset(self):
        queryset = super().get_queryset()
        reservation = self.request.query_params.get('reservation')
        if reservation is not None:
            if not reservation.isdigit():
                raise ValidationError({'reservation': [gettext(
                    "Identifiant de réservation invalide."
                )]})
            queryset = queryset.filter(reservation_id=int(reservation))
        return queryset.order_by('-date_paiement', '-id_paiement')


class PaiementDetailView(_PaiementBaseView, generics.RetrieveAPIView):
    """GET /api/paiements/paiements/<pk>/ — un paiement d'un autre client répond 404."""
