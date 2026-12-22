from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.missions.api_erreurs import en_erreur_api
from apps.missions.models import Mission
from apps.missions.permissions import PeutGererMissions
from apps.missions.serializers.missions import (
    AgentDisponibleSerializer, DateAPlanifierSerializer, DisponibiliteAgentsSerializer, DemarrerMissionSerializer, MissionAgentsSerializer,
    MissionSerializer, ReservationAPlanifierSerializer, TerminerMissionSerializer,
)
from apps.missions.services import agents as service_agents
from apps.missions.services import execution as service_execution
from apps.missions.services import missions as service_missions
from apps.missions.services import planification as service_planification
from apps.reservations.services.exceptions import ErreurMetier


class PaginationMissions(PageNumberPagination):
    """Pagination propre à la liste des missions (aucune pagination globale)."""
    page_size = 20


class _MissionBaseView:
    serializer_class = MissionSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererMissions]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Mission.objects.none()
        return service_missions.missions_accessibles(self.request.user)


class MissionListCreateView(_MissionBaseView, generics.ListCreateAPIView):
    """
    GET  /api/missions/missions/ — les missions visibles de l'appelant, 20 par page
    POST /api/missions/missions/ — créer une mission et affecter ses agents (Chef de la
                                   tournée uniquement)
    """
    pagination_class = PaginationMissions

    @property
    def action_mission(self):
        return 'organiser' if self.request.method == 'POST' else 'consulter_missions'

    def get_queryset(self):
        return super().get_queryset().order_by('-reservation__date_reservation', '-id_mission')

    def perform_create(self, serializer):
        # Le chef vient du jeton d'authentification, jamais du corps de la requête.
        serializer.save(chef=self.request.user.agent)


class MissionDetailView(_MissionBaseView, generics.RetrieveUpdateAPIView):
    """
    GET   /api/missions/missions/<pk>/ — une mission non visible répond 404
    PATCH /api/missions/missions/<pk>/ — remplace les agents (Chef de la tournée, mission
                                         planifiée uniquement)
    """
    http_method_names = ['get', 'patch', 'head', 'options']

    @property
    def action_mission(self):
        return 'organiser' if self.request.method == 'PATCH' else 'consulter_missions'

    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return MissionAgentsSerializer
        return MissionSerializer

    def partial_update(self, request, *args, **kwargs):
        # PATCH ne change que les agents, et ce champ reste obligatoire.
        return self.update(request, *args, **{**kwargs, 'partial': False})

    def perform_update(self, serializer):
        serializer.save(chef=self.request.user.agent)


class _MissionExecutionView(_MissionBaseView, generics.GenericAPIView):
    """Transition d'état avec photo : POST multipart. Refus d'état -> 409, photo -> 400."""
    http_method_names = ['post', 'options']
    parser_classes = [MultiPartParser, FormParser]
    action_mission = 'executer'

    def executer(self, mission, donnees):
        raise NotImplementedError

    @extend_schema(responses=MissionSerializer)
    def post(self, request, *args, **kwargs):
        mission = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            resultat = self.executer(mission, serializer.validated_data)
        except ErreurMetier as erreur:
            raise en_erreur_api(erreur)
        return Response(MissionSerializer(resultat, context=self.get_serializer_context()).data)


class MissionDemarrerView(_MissionExecutionView):
    """POST /api/missions/missions/<pk>/demarrer/ — champ photo_avant (agent affecté ou chef)."""
    serializer_class = DemarrerMissionSerializer

    def executer(self, mission, donnees):
        return service_execution.demarrer_mission(
            mission, utilisateur=self.request.user, photo_avant=donnees['photo_avant'],
        )


class MissionTerminerView(_MissionExecutionView):
    """POST /api/missions/missions/<pk>/terminer/ — champ photo_apres (agent affecté ou chef)."""
    serializer_class = TerminerMissionSerializer

    def executer(self, mission, donnees):
        return service_execution.terminer_mission(
            mission, utilisateur=self.request.user, photo_apres=donnees['photo_apres'],
        )


class ReservationsAPlanifierView(generics.ListAPIView):
    """
    GET /api/missions/reservations-a-planifier/?date=AAAA-MM-JJ — réservations confirmées de
    la date sans mission, avec client, créneau, véhicule et zone du client (Chef d'équipe ou
    Administrateur habilité). La date est obligatoire.
    """
    serializer_class = ReservationAPlanifierSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererMissions]
    action_mission = 'planifier'
    pagination_class = None

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans requête réelle.
        if getattr(self, 'swagger_fake_view', False):
            return service_planification.reservations_a_planifier(None).none()
        parametres = DateAPlanifierSerializer(data=self.request.query_params)
        parametres.is_valid(raise_exception=True)
        return service_planification.reservations_a_planifier(parametres.validated_data['date'])

    @extend_schema(parameters=[OpenApiParameter('date', str, required=True, description='AAAA-MM-JJ')])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AgentListView(generics.ListAPIView):
    """
    GET /api/missions/agents/?date=AAAA-MM-JJ&creneau=matin|soir — agents actifs pour le Chef
    d'équipe (ou l'Administrateur avec comptes.view_agent), sans pagination. Si date et
    créneau sont fournis (les deux ou aucun, sinon 400), chaque agent porte `disponible`.
    """
    serializer_class = AgentDisponibleSerializer
    permission_classes = [permissions.IsAuthenticated, PeutGererMissions]
    action_mission = 'consulter_agents'
    pagination_class = None

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans requête réelle.
        if getattr(self, 'swagger_fake_view', False):
            return []
        parametres = DisponibiliteAgentsSerializer(data=self.request.query_params)
        parametres.is_valid(raise_exception=True)
        try:
            return service_agents.agents_actifs(
                parametres.validated_data.get('date'), parametres.validated_data.get('creneau'),
            )
        except ErreurMetier as erreur:
            raise en_erreur_api(erreur)

    @extend_schema(parameters=[
        OpenApiParameter('date', str, required=False, description='AAAA-MM-JJ (avec creneau)'),
        OpenApiParameter('creneau', str, required=False, description='matin ou soir (avec date)'),
    ])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
