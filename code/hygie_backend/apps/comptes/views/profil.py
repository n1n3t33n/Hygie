from rest_framework import generics, permissions

from apps.comptes.serializers.profil import ProfilCourantSerializer, ProfilModificationSerializer


class ProfilCourantView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/comptes/me/ — profil de l'utilisateur connecté
    PATCH /api/comptes/me/ — modifie ses champs autorisés (email, nom, prenom, telephone ;
                             zone et point_eau_disponible pour un Client) ; PUT -> 405
    """
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_serializer_class(self):
        if self.request is not None and self.request.method == 'PATCH':
            return ProfilModificationSerializer
        return ProfilCourantSerializer

    def get_object(self):
        return self.request.user
