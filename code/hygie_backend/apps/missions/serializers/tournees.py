from rest_framework import serializers

from apps.missions.api_erreurs import en_erreur_api
from apps.missions.models import Tournee
from apps.missions.services import tournees as service_tournees
from apps.reservations.services.exceptions import ErreurMetier


class TourneeSerializer(serializers.ModelSerializer):
    """
    Lecture et création d'une tournée. Aucune règle métier ici : elles vivent dans
    services/tournees.py. Le créateur est toujours l'agent authentifié (imposé par la vue).
    """

    class Meta:
        model = Tournee
        fields = ['id_tournee', 'date_tournee', 'createur']
        read_only_fields = ['id_tournee', 'createur']

    def create(self, validated_data):
        try:
            return service_tournees.creer_tournee(**validated_data)
        except ErreurMetier as erreur:
            raise en_erreur_api(erreur)
