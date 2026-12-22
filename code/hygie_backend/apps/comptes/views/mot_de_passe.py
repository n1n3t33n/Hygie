from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comptes.serializers.mot_de_passe import ChangementMotDePasseSerializer


class ChangementMotDePasseView(APIView):
    """POST /api/comptes/mot-de-passe/ — l'utilisateur connecté change son mot de passe."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ChangementMotDePasseSerializer

    def post(self, request):
        serializer = ChangementMotDePasseSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': 'Mot de passe modifié avec succès.'}, status=status.HTTP_200_OK)
