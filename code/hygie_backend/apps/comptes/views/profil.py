from rest_framework import generics, permissions

from apps.comptes.serializers.profil import ProfilCourantSerializer


class ProfilCourantView(generics.RetrieveAPIView):
    """GET /api/comptes/me/ — profil de l'utilisateur connecté (lecture seule)."""
    serializer_class = ProfilCourantSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user
