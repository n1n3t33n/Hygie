from rest_framework import serializers

from apps.comptes.services import mot_de_passe as service_mot_de_passe
from apps.comptes.services.exceptions import ErreurMetier


class ChangementMotDePasseSerializer(serializers.Serializer):
    """
    Changement de mot de passe (Réf. 26). Les règles vivent dans
    services/mot_de_passe.py ; ce serializer les traduit en erreurs 400 par champ.
    """
    ancien_mot_de_passe = serializers.CharField(write_only=True, trim_whitespace=False)
    nouveau_mot_de_passe = serializers.CharField(write_only=True, trim_whitespace=False)

    def save(self, **kwargs):
        utilisateur = self.context['request'].user
        try:
            service_mot_de_passe.changer_mot_de_passe(
                utilisateur,
                self.validated_data['ancien_mot_de_passe'],
                self.validated_data['nouveau_mot_de_passe'],
            )
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ: [erreur.message]})
        return utilisateur
