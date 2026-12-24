from rest_framework import serializers

from apps.notifications.models import AppareilNotification, Notification, Plateforme


class NotificationSerializer(serializers.ModelSerializer):
    """Lecture seule : une notification n'est créée que par les services métier."""
    lue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'type', 'titre', 'message', 'donnees', 'cree_le', 'lue_le', 'lue']
        read_only_fields = fields


class NombreSerializer(serializers.Serializer):
    """Réponse {"nombre": n} : non lues, ou marquées comme lues par « tout lire »."""
    nombre = serializers.IntegerField(read_only=True)


class AppareilSerializer(serializers.ModelSerializer):
    """
    Enregistrement d'un appareil : {jeton, plateforme}. Le jeton et la plateforme sont
    contrôlés par services/appareils.py ; l'utilisateur vient du jeton d'authentification.
    """
    jeton = serializers.CharField(allow_blank=True, max_length=None)
    plateforme = serializers.ChoiceField(choices=Plateforme.choices)

    class Meta:
        model = AppareilNotification
        fields = ['jeton', 'plateforme', 'cree_le', 'vu_le']
        read_only_fields = ['cree_le', 'vu_le']
        # Le jeton unique d'un autre compte est accepté (il change de compte, voir A1).
        validators = []
