from decimal import Decimal

from rest_framework import serializers

from apps.paiements.models import Paiement
from apps.paiements.serializers.moyens_paiement import MoyenPaiementChamp
from apps.paiements.services import paiements as service_paiements
from apps.reservations.services.exceptions import ErreurMetier


class PaiementSerializer(serializers.ModelSerializer):
    """
    Lecture et enregistrement d'un paiement reçu. Aucune règle métier ici : elles vivent dans
    services/paiements.py. statut_reservation montre l'effet du paiement (confirmation).
    """
    date_paiement = serializers.DateTimeField(required=False)
    mode_paiement = MoyenPaiementChamp()  # code d'un moyen actif (MP2)
    statut_reservation = serializers.CharField(source='reservation.statut', read_only=True)
    # Somme des remboursements (décision du 22/12/2026), annotée par paiements_accessibles.
    montant_rembourse = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Paiement
        fields = [
            'id_paiement', 'reservation', 'statut_reservation',
            'montant', 'montant_rembourse', 'mode_paiement', 'date_paiement',
        ]
        read_only_fields = ['id_paiement']

    def create(self, validated_data):
        try:
            paiement = service_paiements.enregistrer_paiement(**validated_data)
            paiement.montant_rembourse = Decimal('0.00')  # un paiement neuf n'a rien de remboursé
            return paiement
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ or 'non_field_errors': [erreur.message]})
