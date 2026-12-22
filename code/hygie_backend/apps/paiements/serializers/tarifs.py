from rest_framework import serializers

from apps.paiements.models import Tarif
from apps.paiements.services import tarifs as service_tarifs
from apps.reservations.services.exceptions import ErreurMetier


class TarifSerializer(serializers.ModelSerializer):
    """Tarif du catalogue (MCD v3, TARIF). Aucune règle métier ici : voir services/tarifs.py."""

    # Défaut explicite : sans lui, un formulaire (multipart) qui omet « actif » le mettrait à
    # False, car DRF lit une case à cocher absente comme décochée.
    actif = serializers.BooleanField(default=True)

    class Meta:
        model = Tarif
        fields = ['id_tarif', 'nom', 'description', 'prix', 'actif']
        read_only_fields = ['id_tarif']

    def validate_prix(self, valeur):
        try:
            return service_tarifs.valider_prix(valeur)
        except ErreurMetier as erreur:
            raise serializers.ValidationError(erreur.message)
