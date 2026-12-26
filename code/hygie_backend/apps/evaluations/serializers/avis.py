from django.utils.translation import gettext, gettext_lazy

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
        'does_not_exist': gettext_lazy('Mission introuvable.'),
        'incorrect_type': gettext_lazy('Identifiant de mission invalide.'),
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
        fields = [
            'id_avis', 'mission', 'note', 'commentaire', 'cree_le', 'modifie_le',
            'masque', 'masque_le', 'motif_masquage',
        ]
        read_only_fields = [
            'id_avis', 'cree_le', 'modifie_le', 'masque', 'masque_le', 'motif_masquage',
        ]
        validators = []

    def to_representation(self, instance):
        """Le détail de la modération (date, motif) n'est montré qu'à l'Administrateur."""
        donnees = super().to_representation(instance)
        request = self.context.get('request')
        if request is None or request.user.get_role() != 'administrateur':
            donnees.pop('masque_le')
            donnees.pop('motif_masquage')
        return donnees


class AvisModificationSerializer(serializers.Serializer):
    """
    Corps de PATCH /avis/<id>/ (décision du 22/12/2026) : seuls `note` et `commentaire` sont
    modifiables ; tout autre champ (mission, dates, modération...) est refusé en 400. Les
    règles (note valide, délai de 48 h, avis masqué) sont dans services/avis.py.
    """
    note = serializers.IntegerField(required=False)
    commentaire = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        interdits = sorted(set(data) - set(self.fields))
        if interdits:
            raise serializers.ValidationError({
                nom: [gettext("Ce champ n'est pas modifiable.")] for nom in interdits
            })
        return super().to_internal_value(data)


class MasquageAvisSerializer(serializers.Serializer):
    """Corps facultatif de POST /avis/<id>/masquer/ ; la longueur du motif est contrôlée par le service."""
    motif = serializers.CharField(required=False, allow_blank=True)
