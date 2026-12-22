from rest_framework import serializers

from apps.evaluations.models import Avis
from apps.evaluations.services.acces import missions_concernees
from apps.missions.models import Mission


class MissionConcerneeField(serializers.PrimaryKeyRelatedField):
    """
    Mission choisie parmi celles qui concernent l'appelant. Une mission inexistante ou celle
    d'un autre donne la même erreur : l'existence des autres n'est pas révélée.
    """
    default_error_messages = {
        'does_not_exist': 'Mission introuvable.',
        'incorrect_type': 'Identifiant de mission invalide.',
    }

    def get_queryset(self):
        request = self.context.get('request')
        if request is None:  # génération du schéma Swagger
            return Mission.objects.none()
        return missions_concernees(request.user)


class AvisSerializer(serializers.ModelSerializer):
    """
    Lecture et dépôt d'un avis. Aucune règle métier ici : elles vivent dans
    services/avis.py (la note est contrôlée par le service).
    """
    mission = MissionConcerneeField()
    note = serializers.IntegerField()
    commentaire = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = Avis
        fields = ['id_avis', 'mission', 'note', 'commentaire']
        read_only_fields = ['id_avis']
        validators = []
