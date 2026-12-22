from rest_framework import serializers

from apps.comptes.services import profil as service_profil


class ProfilCourantSerializer(serializers.Serializer):
    """
    Profil de l'utilisateur connecté (Réf. 27), lecture seule. Le contenu dépend du rôle ;
    il est composé par services/profil.py.
    """
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    nom = serializers.CharField(read_only=True)
    prenom = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True, allow_null=True)
    telephone = serializers.CharField(read_only=True, required=False)
    zone = serializers.IntegerField(read_only=True, required=False)
    point_eau_disponible = serializers.BooleanField(read_only=True, required=False)
    role_agent = serializers.CharField(read_only=True, required=False)
    groupes = serializers.ListField(child=serializers.CharField(), read_only=True, required=False)

    def to_representation(self, instance):
        return service_profil.donnees_profil(instance)
