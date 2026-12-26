from django.db import transaction

from rest_framework import serializers

from apps.comptes.models.client import Client
from apps.comptes.models.utilisateur import Langue
from apps.comptes.serializers.base import CompteMixin, TelephoneObligatoireMixin
from apps.comptes.services import langues as service_langues


class ClientInscriptionSerializer(TelephoneObligatoireMixin, CompteMixin, serializers.ModelSerializer):
    """
    Inscription publique d'un Client (cas d'utilisation "S'inscrire", 07 UML).
    Champs alignés sur le message 1 du diagramme de séquence P1 validé :
    sInscrire(nom, prenom, telephone, zoneId, pointEauDisponible).
    langue (facultative) : langue des notifications ; sans elle, celle de la requête (L3).
    """
    langue = serializers.ChoiceField(choices=Langue.choices, required=False, write_only=True)

    class Meta:
        model = Client
        fields = [
            'username', 'password', 'email', 'nom', 'prenom',
            'telephone', 'zone', 'point_eau_disponible', 'langue',
        ]

    @transaction.atomic
    def create(self, validated_data):
        validated_data.setdefault('langue', service_langues.langue_demandee())
        utilisateur = self._creer_utilisateur(validated_data)
        return Client.objects.create(utilisateur=utilisateur, **validated_data)