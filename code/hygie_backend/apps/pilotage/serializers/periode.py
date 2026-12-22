from rest_framework import serializers

from apps.pilotage.services import statistiques as service
from apps.reservations.services.exceptions import ErreurMetier


class PeriodeSerializer(serializers.Serializer):
    """Paramètres ?du=AAAA-MM-JJ&au=AAAA-MM-JJ ; par défaut, le mois en cours."""
    du = serializers.DateField(required=False)
    au = serializers.DateField(required=False)

    def validate(self, donnees):
        defaut_du, defaut_au = service.periode_par_defaut()
        du = donnees.get('du', defaut_du)
        au = donnees.get('au', defaut_au)
        try:
            service.verifier_periode(du, au)
        except ErreurMetier as erreur:
            raise serializers.ValidationError({erreur.champ or 'non_field_errors': [erreur.message]})
        return {'du': du, 'au': au}
