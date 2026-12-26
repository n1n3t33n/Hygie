from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.reservations.models import FormuleAbonnement, TypeVehicule
from apps.reservations.services import formules as regles_formules
from apps.reservations.services import types_vehicule as regles_types
from apps.reservations.services.exceptions import ErreurMetier


def _valider(regle, *args, **kwargs):
    try:
        return regle(*args, **kwargs)
    except ErreurMetier as erreur:
        raise serializers.ValidationError(erreur.message)


def _pk_courant(serializer):
    return serializer.instance.pk if serializer.instance is not None else None


class TypeVehiculeSerializer(serializers.ModelSerializer):
    """
    Type de véhicule et prix d'un lavage (décision du 26/12/2026). Aucune règle métier ici :
    voir services/types_vehicule.py. prix vide = « à définir » (type non réservable).
    """
    # Défaut explicite : sans lui, un formulaire (multipart) qui omet « actif » le mettrait à
    # False, car DRF lit une case à cocher absente comme décochée.
    actif = serializers.BooleanField(default=True)
    propose = serializers.BooleanField(source='est_propose', read_only=True)

    class Meta:
        model = TypeVehicule
        fields = ['id_type_vehicule', 'nom', 'prix', 'actif', 'propose']
        read_only_fields = ['id_type_vehicule']
        validators = []  # unicité du nom : services/types_vehicule.py (message clair)

    def validate_nom(self, valeur):
        return _valider(regles_types.valider_nom, valeur, exclure_pk=_pk_courant(self))

    def validate_prix(self, valeur):
        return _valider(regles_types.valider_prix, valeur)


class _PrixParTypeSerializer(serializers.Serializer):
    id_type_vehicule = serializers.IntegerField()
    nom = serializers.CharField()
    prix_mensuel = serializers.DecimalField(max_digits=10, decimal_places=2)


class FormuleAbonnementSerializer(serializers.ModelSerializer):
    """
    Formule d'abonnement (forfait mensuel, décision du 26/12/2026). Aucune règle métier ici :
    voir services/formules.py. prix_par_type donne le prix mensuel de la formule pour chaque
    type de véhicule proposé ; la vue fournit la liste des types (une seule requête).
    """
    actif = serializers.BooleanField(default=True)
    prix_par_type = serializers.SerializerMethodField()

    class Meta:
        model = FormuleAbonnement
        fields = [
            'id_formule', 'nom', 'description', 'lavages_par_mois', 'remise', 'actif',
            'prix_par_type',
        ]
        read_only_fields = ['id_formule']
        validators = []  # unicité du nom : services/formules.py (message clair)

    def validate_nom(self, valeur):
        return _valider(regles_formules.valider_nom, valeur, exclure_pk=_pk_courant(self))

    def validate_lavages_par_mois(self, valeur):
        return _valider(regles_formules.valider_lavages_par_mois, valeur)

    def validate_remise(self, valeur):
        return _valider(regles_formules.valider_remise, Decimal(valeur))

    @extend_schema_field(_PrixParTypeSerializer(many=True))
    def get_prix_par_type(self, formule):
        types = self.context.get('types_proposes')
        if types is None:
            types = list(regles_types.types_proposes())
        return [
            {
                'id_type_vehicule': type_vehicule.pk,
                'nom': type_vehicule.nom,
                'prix_mensuel': str(regles_formules.calculer_prix_mensuel(
                    lavages_par_mois=formule.lavages_par_mois,
                    remise=formule.remise,
                    prix_lavage=type_vehicule.prix,
                ).quantize(Decimal('0.01'))),
            }
            for type_vehicule in types
        ]
