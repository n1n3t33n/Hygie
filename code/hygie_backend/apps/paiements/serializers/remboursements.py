from rest_framework import serializers

from apps.paiements.models import Remboursement
from apps.paiements.serializers.moyens_paiement import MoyenPaiementChamp
from apps.paiements.services import remboursements as service_remboursements
from apps.reservations.services.exceptions import ErreurMetier


class RemboursementSerializer(serializers.ModelSerializer):
    """
    Lecture et enregistrement d'un remboursement fait hors application. Aucune règle métier ici :
    elles vivent dans services/remboursements.py. enregistre_par vient de la requête
    authentifiée, jamais du corps de la requête.
    """
    date_remboursement = serializers.DateTimeField(required=False)
    mode = MoyenPaiementChamp()  # code d'un moyen actif (MP2)
    reservation = serializers.IntegerField(source='paiement.reservation_id', read_only=True)

    class Meta:
        model = Remboursement
        fields = [
            'id_remboursement', 'paiement', 'reservation', 'montant', 'mode',
            'date_remboursement', 'motif', 'enregistre_par', 'cree_le',
        ]
        read_only_fields = ['id_remboursement', 'enregistre_par', 'cree_le']

    def create(self, validated_data):
        try:
            return service_remboursements.enregistrer_remboursement(
                enregistre_par=self.context['request'].user, **validated_data,
            )
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ or 'non_field_errors': [erreur.message]})
