from rest_framework import serializers

from apps.paiements.models import PaiementAbonnement
from apps.paiements.serializers.moyens_paiement import MoyenPaiementChamp
from apps.paiements.services import paiements_abonnement as service_paiements_abonnement
from apps.reservations.models import Abonnement
from apps.reservations.services.exceptions import ErreurMetier


class PaiementAbonnementSerializer(serializers.ModelSerializer):
    """
    Lecture et enregistrement du paiement d'un mois d'abonnement (forfait mensuel). Aucune règle
    métier ici : voir services/paiements_abonnement.py.

    date_periode (écriture) : n'importe quel jour du mois d'abonnement réglé ; debut_periode
    (lecture) : premier jour de ce mois. À l'enregistrement seulement, la réponse liste aussi
    reservations_confirmees : les lavages compris que ce paiement vient de confirmer.
    """
    abonnement = serializers.PrimaryKeyRelatedField(queryset=Abonnement.objects.all())
    date_periode = serializers.DateField(write_only=True)
    date_paiement = serializers.DateTimeField(required=False)
    mode_paiement = MoyenPaiementChamp()  # code d'un moyen actif (MP2)

    class Meta:
        model = PaiementAbonnement
        fields = [
            'id_paiement_abonnement', 'abonnement', 'date_periode', 'debut_periode',
            'montant', 'mode_paiement', 'date_paiement',
        ]
        read_only_fields = ['id_paiement_abonnement', 'debut_periode']

    def create(self, validated_data):
        try:
            return service_paiements_abonnement.enregistrer_paiement_abonnement(**validated_data)
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ or 'non_field_errors': [erreur.message]})

    def to_representation(self, instance):
        donnees = super().to_representation(instance)
        confirmees = getattr(instance, 'reservations_confirmees', None)
        if confirmees is not None:
            donnees['reservations_confirmees'] = [r.pk for r in confirmees]
        return donnees
