from rest_framework import serializers

from apps.paiements.models import Paiement
from apps.paiements.services import paiements as service_paiements
from apps.reservations.services.exceptions import ErreurMetier


class PaiementSerializer(serializers.ModelSerializer):
    """
    Lecture et enregistrement d'un paiement reçu. Aucune règle métier ici : elles vivent dans
    services/paiements.py. statut_reservation montre l'effet du paiement (confirmation).
    """
    date_paiement = serializers.DateTimeField(required=False)
    statut_reservation = serializers.CharField(source='reservation.statut', read_only=True)

    class Meta:
        model = Paiement
        fields = [
            'id_paiement', 'reservation', 'statut_reservation',
            'montant', 'mode_paiement', 'date_paiement',
        ]
        read_only_fields = ['id_paiement']

    def create(self, validated_data):
        try:
            return service_paiements.enregistrer_paiement(**validated_data)
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ or 'non_field_errors': [erreur.message]})
