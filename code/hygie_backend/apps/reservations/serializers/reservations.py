from decimal import Decimal

from rest_framework import serializers
from rest_framework.fields import empty
from rest_framework.settings import api_settings

from apps.comptes.models import Zone
from apps.comptes.services import lieu as regles_lieu
from apps.reservations.models import Abonnement, Reservation, TypeVehicule, Vehicule
from apps.reservations.services import abonnements as service_abonnements
from apps.reservations.services import reservations as service_reservations
from apps.reservations.services import vehicules as service_vehicules
from apps.reservations.services.exceptions import ErreurMetier


def _en_erreur_de_validation(erreur):
    """Traduit une ErreurMetier du service en erreur 400 DRF, rattachée à son champ."""
    if erreur.champ:
        return serializers.ValidationError({erreur.champ: [erreur.message]})
    # Même forme de réponse (un dictionnaire) que pour une erreur rattachée à un champ.
    return serializers.ValidationError({api_settings.NON_FIELD_ERRORS_KEY: [erreur.message]})


class _VehiculeDuClientField(serializers.PrimaryKeyRelatedField):
    """
    Véhicule choisi parmi ceux de l'appelant. Un véhicule inexistant ou appartenant à un autre
    client donne exactement la même erreur : l'existence des autres n'est pas révélée.
    """

    def get_queryset(self):
        request = self.context.get('request')
        if request is None:  # génération du schéma Swagger
            return Vehicule.objects.none()
        return service_vehicules.vehicules_accessibles(request.user)


class _AbonnementDuClientField(serializers.PrimaryKeyRelatedField):
    """Même principe que pour le véhicule, appliqué aux abonnements."""

    def get_queryset(self):
        request = self.context.get('request')
        if request is None:  # génération du schéma Swagger
            return Abonnement.objects.none()
        return service_abonnements.abonnements_accessibles(request.user)


class _BooleenFacultatif(serializers.BooleanField):
    """
    Booléen réellement facultatif, y compris en multipart / formulaire : DRF lit sinon un
    booléen absent d'un formulaire comme « faux », ce qui fausserait RG1 et memoriser_lieu.
    """
    default_empty_html = empty


class ReservationSerializer(serializers.ModelSerializer):
    """
    Lecture et création d'une réservation. Aucune règle métier ici : elles vivent dans
    services/reservations.py.

    Le client est toujours l'utilisateur authentifié (imposé par la vue) et le statut est
    toujours « en attente » à la création : ni l'un ni l'autre ne se lit dans le corps de la
    requête. Le motif d'annulation est en lecture seule. Aucune modification après création
    (on annule puis on recrée).

    Lieu (décision du 22/12/2026) : zone, repere, latitude, longitude sont facultatifs ;
    absents, le dernier lieu mémorisé du profil est repris. point_eau_disponible (RG1) et
    memoriser_lieu (défaut : oui) ne servent qu'à la création et ne sont pas relus.

    Prix (décision du 26/12/2026) : type_vehicule est obligatoire sans véhicule enregistré (sinon
    c'est celui du véhicule). montant est figé à la création (0 = lavage compris dans
    l'abonnement) ; montant_paye et reste_a_payer suivent les paiements reçus.
    """
    vehicule = _VehiculeDuClientField(required=False, allow_null=True)
    type_vehicule = serializers.PrimaryKeyRelatedField(
        queryset=TypeVehicule.objects.all(), required=False,
    )
    type_vehicule_nom = serializers.CharField(source='type_vehicule.nom', read_only=True)
    # Annotés par services.reservations.avec_soldes (une requête pour toute la liste).
    montant_paye = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    reste_a_payer = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    abonnement = _AbonnementDuClientField(required=False, allow_null=True)
    zone = serializers.PrimaryKeyRelatedField(queryset=Zone.objects.all(), required=False)
    repere = serializers.CharField(
        required=False, allow_blank=True, max_length=regles_lieu.REPERE_LONGUEUR_MAX,
    )
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True,
        min_value=-regles_lieu.LATITUDE_MAX, max_value=regles_lieu.LATITUDE_MAX,
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True,
        min_value=-regles_lieu.LONGITUDE_MAX, max_value=regles_lieu.LONGITUDE_MAX,
    )
    point_eau_disponible = _BooleenFacultatif(required=False, write_only=True)
    memoriser_lieu = _BooleenFacultatif(required=False, default=True, write_only=True)

    class Meta:
        model = Reservation
        fields = [
            'id_reservation', 'client', 'date_reservation', 'creneau',
            'statut', 'motif_annulation', 'vehicule', 'type_vehicule', 'type_vehicule_nom',
            'abonnement', 'montant', 'montant_paye', 'reste_a_payer',
            'zone', 'repere', 'latitude', 'longitude',
            'point_eau_disponible', 'memoriser_lieu',
        ]
        read_only_fields = ['id_reservation', 'client', 'statut', 'motif_annulation', 'montant']
        # L'unicité du créneau est portée par le service et la contrainte en base.
        validators = []

    def create(self, validated_data):
        lieu = {
            champ: validated_data.pop(champ)
            for champ in service_reservations.CHAMPS_LIEU if champ in validated_data
        }
        try:
            reservation = service_reservations.creer_reservation(lieu=lieu, **validated_data)
        except ErreurMetier as erreur:
            raise _en_erreur_de_validation(erreur)
        # Une réservation neuve n'a encore reçu aucun paiement.
        reservation.montant_paye = Decimal('0.00')
        reservation.reste_a_payer = reservation.montant
        return reservation