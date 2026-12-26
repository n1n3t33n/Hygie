from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.reservations.api_erreurs import ConfirmationRequise
from apps.reservations.models import Abonnement
from apps.reservations.permissions import PeutGererAbonnements
from apps.reservations.serializers.abonnements import (
    AbonnementFinSerializer,
    AbonnementSerializer,
    DateDuMoisSerializer,
    EtatMoisSerializer,
)
from apps.reservations.services import abonnements as service_abonnements
from apps.reservations.services import forfaits
from apps.reservations.services.exceptions import ErreurMetier


class _AbonnementBaseView:
    permission_classes = [permissions.IsAuthenticated, PeutGererAbonnements]

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Abonnement.objects.none()
        return service_abonnements.abonnements_accessibles(self.request.user).select_related(
            'formule', 'type_vehicule',
        ).order_by('-date_debut', 'id_abonnement')


class AbonnementListCreateView(_AbonnementBaseView, generics.ListCreateAPIView):
    """
    GET  /api/reservations/abonnements/ — mes abonnements (Client) ou tous (Administrateur habilité)
    POST /api/reservations/abonnements/ — souscrire (Client pour lui-même ; Administrateur habilité
                                          pour un client précisé dans le champ « client »)
    """
    serializer_class = AbonnementSerializer


class AbonnementDetailView(_AbonnementBaseView, generics.RetrieveUpdateAPIView):
    """
    GET   /api/reservations/abonnements/<pk>/ — détail
    PATCH /api/reservations/abonnements/<pk>/ — mettre fin à l'abonnement (date_fin uniquement) ;
          si des réservations dépassent la nouvelle fin : 409 « confirmation_requise », puis le
          demandeur renvoie la requête avec annuler_reservations true ou false

    Pas de PUT (inutile : un seul champ est modifiable) ni de DELETE (on met fin à un
    abonnement, on ne l'efface pas). Un abonnement d'un autre client répond 404.
    """
    serializer_class = AbonnementFinSerializer
    http_method_names = ['get', 'patch', 'head', 'options']

    def update(self, request, *args, **kwargs):
        try:
            return super().update(request, *args, **kwargs)
        except ConfirmationRequise as question:
            # 409 : des réservations seraient annulées, on attend la réponse du demandeur.
            return Response(question.payload, status=question.status_code)

class AbonnementMoisView(_AbonnementBaseView, generics.GenericAPIView):
    """
    GET /api/reservations/abonnements/<pk>/mois/?date=AAAA-MM-JJ — situation du mois
        d'abonnement qui contient la date (par défaut aujourd'hui) : lavages compris, utilisés
        et restants, prix mensuel, montant payé et reste à payer. Date hors de la période de
        l'abonnement : 400. Un abonnement d'un autre client répond 404.
    """
    serializer_class = EtatMoisSerializer

    @extend_schema(parameters=[DateDuMoisSerializer])
    def get(self, request, *args, **kwargs):
        abonnement = self.get_object()
        parametres = DateDuMoisSerializer(data=request.query_params)
        parametres.is_valid(raise_exception=True)
        jour = parametres.validated_data.get('date') or timezone.localdate()
        try:
            etat = forfaits.etat_du_mois(abonnement, jour)
        except ErreurMetier as erreur:
            raise ValidationError({erreur.champ or 'date': [erreur.message]})
        return Response(EtatMoisSerializer(etat).data)
