from rest_framework import serializers

from apps.comptes.models.utilisateur import Langue
from apps.comptes.models.zone import Zone
from apps.comptes.services import lieu as regles_lieu
from apps.comptes.services import profil as service_profil
from apps.comptes.services.exceptions import ErreurMetier


class ProfilCourantSerializer(serializers.Serializer):
    """
    Profil de l'utilisateur connecté (Réf. 27). Le contenu dépend du rôle ; il est composé
    par services/profil.py. Ce serializer ne sert qu'à la lecture ; la modification passe par
    ProfilModificationSerializer.
    """
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    nom = serializers.CharField(read_only=True)
    prenom = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True, allow_null=True)
    langue = serializers.ChoiceField(choices=Langue.choices, read_only=True)
    telephone = serializers.CharField(read_only=True, required=False)
    zone = serializers.IntegerField(read_only=True, required=False)
    point_eau_disponible = serializers.BooleanField(read_only=True, required=False)
    repere = serializers.CharField(read_only=True, required=False)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, read_only=True, required=False, allow_null=True,
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, read_only=True, required=False, allow_null=True,
    )
    role_agent = serializers.CharField(read_only=True, required=False)
    groupes = serializers.ListField(child=serializers.CharField(), read_only=True, required=False)

    def to_representation(self, instance):
        return service_profil.donnees_profil(instance)


class ProfilModificationSerializer(serializers.Serializer):
    """
    Modification partielle de son propre profil (PATCH). Le serializer ne contrôle que le
    format (email valide, zone existante) ; les champs autorisés selon le rôle et le
    téléphone non vide sont des règles de services/profil.py. Un champ non modifiable
    (username, role, is_active, is_staff...) est refusé en 400. La réponse est le profil
    complet, comme pour le GET.
    """
    email = serializers.EmailField(required=False)
    nom = serializers.CharField(required=False, max_length=150)
    prenom = serializers.CharField(required=False, max_length=150)
    # Langue des notifications et des push (services/langues.py, L2).
    langue = serializers.ChoiceField(choices=Langue.choices, required=False)
    telephone = serializers.CharField(required=False, max_length=30, allow_blank=True)
    zone = serializers.PrimaryKeyRelatedField(queryset=Zone.objects.all(), required=False)
    point_eau_disponible = serializers.BooleanField(required=False)
    repere = serializers.CharField(
        required=False, allow_blank=True, max_length=regles_lieu.REPERE_LONGUEUR_MAX,
    )
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True,
        min_value=-regles_lieu.LATITUDE_MAX, max_value=regles_lieu.LATITUDE_MAX,
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True,
        min_value=-regles_lieu.LONGITUDE_MAX, max_value=regles_lieu.LONGITUDE_MAX,
    )

    def to_internal_value(self, data):
        utilisateur = self.context['request'].user
        try:
            service_profil.verifier_champs_modifiables(utilisateur, data.keys())
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ: [erreur.message]})
        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        try:
            return service_profil.modifier_profil(instance, validated_data)
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ: [erreur.message]})

    def to_representation(self, instance):
        return service_profil.donnees_profil(instance)
