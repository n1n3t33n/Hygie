from rest_framework import generics, permissions
from rest_framework.pagination import PageNumberPagination

from apps.missions.models import Tournee
from apps.missions.permissions import PeutGererMissions
from apps.missions.serializers.tournees import TourneeSerializer
from apps.missions.services import tournees as service_tournees


class PaginationTournees(PageNumberPagination):
    """Pagination propre à la liste des tournées (aucune pagination globale)."""
    page_size = 20


class _TourneeBaseView:
    serializer_class = TourneeSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererMissions]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Tournee.objects.none()
        return service_tournees.tournees_accessibles(self.request.user).select_related('createur')


class TourneeListCreateView(_TourneeBaseView, generics.ListCreateAPIView):
    """
    GET  /api/missions/tournees/ — mes tournées (Chef d'équipe) ou toutes (Administrateur
                                   habilité), 20 par page
    POST /api/missions/tournees/ — créer une tournée (Chef d'équipe uniquement)
    """
    pagination_class = PaginationTournees

    @property
    def action_mission(self):
        return 'creer_tournee' if self.request.method == 'POST' else 'consulter_tournees'

    def get_queryset(self):
        return super().get_queryset().order_by('-date_tournee', '-id_tournee')

    def perform_create(self, serializer):
        # Le créateur vient du jeton d'authentification, jamais du corps de la requête.
        serializer.save(createur=self.request.user.agent)


class TourneeDetailView(_TourneeBaseView, generics.RetrieveAPIView):
    """GET /api/missions/tournees/<pk>/ — la tournée d'un autre chef répond 404."""
    action_mission = 'consulter_tournees'
