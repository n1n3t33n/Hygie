from rest_framework import serializers

from apps.comptes.models import Agent
from apps.missions.api_erreurs import en_erreur_api
from apps.missions.models import Mission, Tournee
from apps.missions.services import missions as service_missions
from apps.reservations.models import Reservation
from apps.reservations.services.exceptions import ErreurMetier


class MissionSerializer(serializers.ModelSerializer):
    """
    Lecture et création d'une mission. Aucune règle métier ici : elles vivent dans
    services/missions.py. Le chef est toujours l'agent authentifié (imposé par la vue) ;
    le statut est dérivé ; les photos se déposent par les actions démarrer et terminer.
    """
    reservation = serializers.PrimaryKeyRelatedField(queryset=Reservation.objects.all())
    tournee = serializers.PrimaryKeyRelatedField(queryset=Tournee.objects.all())
    agents = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Agent.objects.all(), allow_empty=False,
    )
    statut = serializers.CharField(read_only=True)

    class Meta:
        model = Mission
        fields = [
            'id_mission', 'reservation', 'tournee', 'agents', 'statut',
            'demarree_le', 'terminee_le', 'photo_avant', 'photo_apres',
        ]
        read_only_fields = ['id_mission', 'demarree_le', 'terminee_le', 'photo_avant', 'photo_apres']

    def create(self, validated_data):
        try:
            return service_missions.creer_mission(**validated_data)
        except ErreurMetier as erreur:
            raise en_erreur_api(erreur)


class MissionAgentsSerializer(serializers.Serializer):
    """Remplacement de la liste des agents d'une mission planifiée (M4)."""
    agents = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Agent.objects.all(), allow_empty=False,
    )

    def update(self, instance, validated_data):
        try:
            return service_missions.modifier_agents(instance, **validated_data)
        except ErreurMetier as erreur:
            raise en_erreur_api(erreur)

    def to_representation(self, instance):
        return MissionSerializer(instance, context=self.context).data


class DemarrerMissionSerializer(serializers.Serializer):
    """Corps multipart de « démarrer » : la photo avant (RG2), image valide obligatoire."""
    photo_avant = serializers.ImageField()


class TerminerMissionSerializer(serializers.Serializer):
    """Corps multipart de « terminer » : la photo après (RG2), image valide obligatoire."""
    photo_apres = serializers.ImageField()


class ReservationAPlanifierSerializer(serializers.Serializer):
    """Réservation confirmée sans mission, avec de quoi regrouper (client, zone, véhicule)."""
    id_reservation = serializers.IntegerField()
    date_reservation = serializers.DateField()
    creneau = serializers.CharField()
    client = serializers.SerializerMethodField()
    zone = serializers.SerializerMethodField()
    vehicule = serializers.SerializerMethodField()

    def get_client(self, reservation) -> dict:
        return {'id': reservation.client_id, 'nom': str(reservation.client)}

    def get_zone(self, reservation) -> dict:
        zone = reservation.client.zone
        return {'id_zone': zone.pk, 'nom': zone.nom}

    def get_vehicule(self, reservation) -> dict | None:
        vehicule = reservation.vehicule
        if vehicule is None:
            return None
        return {
            'id_vehicule': vehicule.pk,
            'immatriculation': vehicule.immatriculation,
            'type_vehicule': vehicule.type_vehicule,
        }


class DateAPlanifierSerializer(serializers.Serializer):
    """Paramètre de requête obligatoire ?date=AAAA-MM-JJ."""
    date = serializers.DateField()
