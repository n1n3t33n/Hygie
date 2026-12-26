from django.utils.translation import gettext

from rest_framework import serializers
from rest_framework.relations import PKOnlyObject

from apps.paiements.models import MoyenPaiement
from apps.paiements.services import moyens_paiement as service_moyens
from apps.reservations.services.exceptions import ErreurMetier


class MoyenPaiementSerializer(serializers.ModelSerializer):
    """Moyen de paiement accepté. Aucune règle métier ici : voir services/moyens_paiement.py."""

    # Défaut explicite (même raison que pour les tarifs : case absente d'un formulaire).
    actif = serializers.BooleanField(default=True)

    class Meta:
        model = MoyenPaiement
        fields = ['id_moyen_paiement', 'code', 'nom', 'instructions', 'ordre', 'actif']
        read_only_fields = ['id_moyen_paiement']

    def validate_code(self, valeur):
        try:
            return service_moyens.verifier_code_inchange(self.instance, valeur)
        except ErreurMetier as erreur:
            raise serializers.ValidationError(erreur.message)


class MoyenPaiementChamp(serializers.SlugRelatedField):
    """
    Moyen de paiement désigné par son code (« wave », « especes »...) dans les paiements,
    paiements d'abonnement et remboursements : le contrat d'API reste une chaîne de caractères.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault('queryset', MoyenPaiement.objects.all())
        kwargs.setdefault(
            'help_text', gettext(
                "Code d'un moyen de paiement actif (liste : /api/paiements/moyens-paiement/)."
            ),
        )
        super().__init__(slug_field='code', **kwargs)

    def use_pk_only_optimization(self):
        # La clé étrangère pointe sur `code` : la colonne contient déjà la valeur à afficher,
        # inutile de charger le moyen de paiement (une requête de moins par ligne).
        return True

    def to_representation(self, valeur):
        return valeur.pk if isinstance(valeur, PKOnlyObject) else valeur.code
