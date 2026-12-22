from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.pilotage.permissions import PeutConsulterStatistiques
from apps.pilotage.serializers.periode import PeriodeSerializer
from apps.pilotage.services import statistiques as service


class StatistiquesView(APIView):
    """
    GET /api/pilotage/statistiques/?du=AAAA-MM-JJ&au=AAAA-MM-JJ
    Tableau de bord de l'Administrateur (lecture seule) ; calcul dans services/statistiques.py.
    """
    permission_classes = [PeutConsulterStatistiques]

    @extend_schema(
        parameters=[
            OpenApiParameter('du', OpenApiTypes.DATE, description="Début (défaut : 1er du mois)"),
            OpenApiParameter('au', OpenApiTypes.DATE, description="Fin incluse (défaut : aujourd'hui)"),
        ],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        periode = PeriodeSerializer(data=request.query_params)
        periode.is_valid(raise_exception=True)
        return Response(service.statistiques(**periode.validated_data))
