from django.utils.translation import gettext

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from apps.paiements.models import Remboursement
from apps.paiements.permissions import PeutGererRemboursements
from apps.paiements.serializers.remboursements import RemboursementSerializer
from apps.paiements.services import remboursements as service_remboursements


class PaginationRemboursements(PageNumberPagination):
    page_size = 20


def _identifiant(valeur, champ):
    if not valeur.isdigit():
        raise ValidationError({champ: [gettext("Identifiant invalide.")]})
    return int(valeur)


class _RemboursementBaseView:
    serializer_class = RemboursementSerializer
    permission_classes = [PeutGererRemboursements]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Remboursement.objects.none()
        return service_remboursements.remboursements_accessibles(self.request.user)


class RemboursementListCreateView(_RemboursementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/paiements/remboursements/ — remboursements de mes paiements (Client) ou tous
                                          (Administrateur habilité), 20 par page,
                                          filtres facultatifs ?paiement=<id> et ?reservation=<id>
    POST /api/paiements/remboursements/ — enregistrer un remboursement fait hors application
                                          (Administrateur habilité)
    """
    pagination_class = PaginationRemboursements

    def get_queryset(self):
        queryset = super().get_queryset()
        for champ, filtre in (('paiement', 'paiement_id'), ('reservation', 'paiement__reservation_id')):
            valeur = self.request.query_params.get(champ)
            if valeur is not None:
                queryset = queryset.filter(**{filtre: _identifiant(valeur, champ)})
        return queryset.order_by('-date_remboursement', '-id_remboursement')


class RemboursementDetailView(_RemboursementBaseView, generics.RetrieveAPIView):
    """GET /api/paiements/remboursements/<pk>/ — le remboursement d'un autre client répond 404."""
