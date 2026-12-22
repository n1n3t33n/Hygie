from rest_framework import serializers

from apps.evaluations.models import Signalement

from .avis import MissionConcerneeField


class SignalementSerializer(serializers.ModelSerializer):
    """
    Lecture et création d'un signalement. Le type est en lecture seule : il est déduit de
    l'auteur par services/signalements.py. La description est contrôlée par le service.
    """
    mission = MissionConcerneeField()
    description = serializers.CharField(allow_blank=True)

    class Meta:
        model = Signalement
        fields = ['id_signalement', 'mission', 'type_signalement', 'description']
        read_only_fields = ['id_signalement', 'type_signalement']
