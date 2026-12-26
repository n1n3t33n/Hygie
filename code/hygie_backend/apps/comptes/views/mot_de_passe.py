from django.utils.translation import gettext

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.comptes.serializers.mot_de_passe import (
    ChangementMotDePasseSerializer, ConfirmationReinitialisationSerializer, DemandeCodeSerializer,
)
from apps.comptes.services.reinitialisation import MESSAGE_DEMANDE


class ChangementMotDePasseView(APIView):
    """POST /api/comptes/mot-de-passe/ — l'utilisateur connecté change son mot de passe."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ChangementMotDePasseSerializer

    def post(self, request):
        serializer = ChangementMotDePasseSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': gettext(
            "Mot de passe modifié avec succès."
        )}, status=status.HTTP_200_OK)


class _ReinitialisationAnonymeView(APIView):
    """Base : routes anonymes limitées par la portée « mot_de_passe_oublie »."""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'mot_de_passe_oublie'


class DemandeCodeReinitialisationView(_ReinitialisationAnonymeView):
    """POST /api/comptes/mot-de-passe-oublie/ — toujours 202, que l'adresse existe ou non."""
    serializer_class = DemandeCodeSerializer

    def post(self, request):
        serializer = DemandeCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': MESSAGE_DEMANDE}, status=status.HTTP_202_ACCEPTED)


class ConfirmationReinitialisationView(_ReinitialisationAnonymeView):
    """POST /api/comptes/mot-de-passe-oublie/confirmer/ — code + nouveau mot de passe."""
    serializer_class = ConfirmationReinitialisationSerializer

    def post(self, request):
        serializer = ConfirmationReinitialisationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': gettext(
            "Mot de passe réinitialisé avec succès."
        )}, status=status.HTTP_200_OK)
