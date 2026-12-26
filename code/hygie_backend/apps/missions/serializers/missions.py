from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.comptes.models import Agent
from apps.missions.api_erreurs import en_erreur_api
from apps.missions.models import Mission, Tournee
from apps.missions.services import formats_reservation, missions as service_missions
from apps.reservations.models import Reservation
from apps.reservations.services.exceptions import ErreurMetier


class _ClientContactSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nom = serializers.CharField()
    prenom = serializers.CharField()
    telephone = serializers.CharField()


class _ZoneDetailSerializer(serializers.Serializer):
    id_zone = serializers.IntegerField()
    nom = serializers.CharField()
    type_zone = serializers.CharField()


class _VehiculeDetailSerializer(serializers.Serializer):
    id_vehicule = serializers.IntegerField()
    immatriculation = serializers.CharField()
    type_vehicule = serializers.CharField()


class _TypeVehiculeSerializer(serializers.Serializer):
    id_type_vehicule = serializers.IntegerField()
    nom = serializers.CharField()


class _LieuSerializer(serializers.Serializer):
    zone = _ZoneDetailSerializer()
    repere = serializers.CharField()
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, allow_null=True)


class DetailReservationSerializer(serializers.Serializer):
    """Forme documentée (schéma) du détail de la réservation d'une mission, lecture seule."""
    date_reservation = serializers.DateField()
    creneau = serializers.CharField()
    statut = serializers.CharField()
    client = _ClientContactSerializer()
    lieu = _LieuSerializer()
    type_vehicule = _TypeVehiculeSerializer()
    vehicule = _VehiculeDetailSerializer(allow_null=True)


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
    detail_reservation = serializers.SerializerMethodField()

    class Meta:
        model = Mission
        fields = [
            'id_mission', 'reservation', 'tournee', 'agents', 'statut', 'detail_reservation',
            'demarree_le', 'terminee_le', 'photo_avant', 'photo_apres',
        ]
        read_only_fields = ['id_mission', 'demarree_le', 'terminee_le', 'photo_avant', 'photo_apres']

    @extend_schema_field(DetailReservationSerializer)
    def get_detail_reservation(self, mission) -> dict:
        """
        Décision du 22/12/2026 : l'agent voit le lieu figé sur la réservation, le véhicule, le créneau et le
        contact du client. Même visibilité que la mission ; composé par
        services/formats_reservation.py (relations chargées par missions_accessibles).
        """
        return formats_reservation.format_detail_reservation(mission.reservation)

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
    """Réservation confirmée sans mission, avec de quoi regrouper (client, zone du lieu, véhicule)."""
    id_reservation = serializers.IntegerField()
    date_reservation = serializers.DateField()
    creneau = serializers.CharField()
    client = serializers.SerializerMethodField()
    zone = serializers.SerializerMethodField()
    type_vehicule = serializers.SerializerMethodField()
    vehicule = serializers.SerializerMethodField()

    def get_client(self, reservation) -> dict:
        return {'id': reservation.client_id, 'nom': str(reservation.client)}

    def get_zone(self, reservation) -> dict:
        return formats_reservation.format_zone(reservation.zone)

    @extend_schema_field(_TypeVehiculeSerializer)
    def get_type_vehicule(self, reservation):
        return formats_reservation.format_type_vehicule(reservation.type_vehicule)

    def get_vehicule(self, reservation) -> dict | None:
        return formats_reservation.format_vehicule(reservation.vehicule)


class DateAPlanifierSerializer(serializers.Serializer):
    """Paramètre de requête obligatoire ?date=AAAA-MM-JJ."""
    date = serializers.DateField()


class DisponibiliteAgentsSerializer(serializers.Serializer):
    """
    Paramètres de requête facultatifs ?date=AAAA-MM-JJ&creneau=matin|soir. Leur association
    (les deux ou aucun) est une règle contrôlée par services/agents.py.
    """
    date = serializers.DateField(required=False)
    creneau = serializers.CharField(required=False)


class AgentDisponibleSerializer(serializers.Serializer):
    """Agent actif proposé au Chef d'équipe ; `disponible` seulement si date et créneau fournis."""
    id = serializers.IntegerField()
    nom = serializers.CharField()
    prenom = serializers.CharField()
    role = serializers.CharField()
    disponible = serializers.BooleanField(required=False)
