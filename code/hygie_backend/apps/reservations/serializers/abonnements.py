from django.utils.translation import gettext

from rest_framework import serializers

from apps.comptes.models import Client
from apps.reservations.api_erreurs import ConfirmationRequise
from apps.reservations.models import Abonnement, FormuleAbonnement, TypeVehicule
from apps.reservations.services import abonnements as service_abonnements
from apps.reservations.services.exceptions import AnnulationAConfirmer, ErreurMetier


# Valeurs du forfait recopiées et figées à la souscription (A4), en lecture seule.
VALEURS_FIGEES = ['lavages_par_mois', 'remise', 'prix_mensuel']
CHAMPS_ABONNEMENT = [
    'id_abonnement', 'formule', 'formule_nom', 'type_vehicule', 'type_vehicule_nom',
    *VALEURS_FIGEES, 'date_debut', 'date_fin', 'client',
]


def _en_erreur_de_validation(erreur):
    """Traduit une ErreurMetier du service en erreur 400 DRF, rattachée à son champ."""
    if erreur.champ:
        return serializers.ValidationError({erreur.champ: [erreur.message]})
    return serializers.ValidationError(erreur.message)


class AbonnementSerializer(serializers.ModelSerializer):
    """
    Lecture et création d'un abonnement. Aucune règle métier ici : elles vivent dans
    services/abonnements.py.

    Forfait mensuel (décision du 26/12/2026) : on souscrit une formule pour un type de véhicule ;
    le nombre de lavages par mois, la remise et le prix mensuel sont figés à la souscription.

    Le propriétaire dépend du rôle de l'appelant :
      - Client         : toujours lui-même, le champ « client » du corps est ignoré ;
      - Administrateur : le champ « client » est obligatoire (il crée pour un client).
    """
    client = serializers.PrimaryKeyRelatedField(queryset=Client.objects.all(), required=False)
    formule_nom = serializers.CharField(source='formule.nom', read_only=True)
    type_vehicule_nom = serializers.CharField(source='type_vehicule.nom', read_only=True)
    # Formule active et type proposé (A4, vérifiés par le service).
    formule = serializers.PrimaryKeyRelatedField(queryset=FormuleAbonnement.objects.all())
    type_vehicule = serializers.PrimaryKeyRelatedField(queryset=TypeVehicule.objects.all())

    class Meta:
        model = Abonnement
        fields = CHAMPS_ABONNEMENT
        read_only_fields = ['id_abonnement', *VALEURS_FIGEES]

    def validate(self, attrs):
        # Création uniquement : la modification passe par AbonnementFinSerializer.
        utilisateur = self.context['request'].user
        if utilisateur.get_role() == 'client':
            attrs['client'] = utilisateur.client
        elif 'client' not in attrs:
            raise serializers.ValidationError(
                {'client': [gettext("Ce champ est obligatoire pour un administrateur.")]}
            )
        return attrs

    def create(self, validated_data):
        try:
            return service_abonnements.creer_abonnement(**validated_data)
        except ErreurMetier as erreur:
            raise _en_erreur_de_validation(erreur)


class AbonnementFinSerializer(serializers.ModelSerializer):
    """
    Modification d'un abonnement (règle A1) : seuls date_fin et, en réponse à la question
    posée par l'API, annuler_reservations peuvent être envoyés. Tout autre champ est refusé
    explicitement plutôt qu'ignoré en silence.

    annuler_reservations (facultatif, jamais renvoyé) : si le raccourcissement laisse des
    réservations au-delà de la nouvelle fin, l'API répond 409 « confirmation_requise » avec la
    liste ; le demandeur renvoie alors la même requête avec true (annuler aussi ces
    réservations) ou false (renoncer à raccourcir).
    """
    annuler_reservations = serializers.BooleanField(
        required=False, allow_null=True, write_only=True,
    )
    formule_nom = serializers.CharField(source='formule.nom', read_only=True)
    type_vehicule_nom = serializers.CharField(source='type_vehicule.nom', read_only=True)

    class Meta:
        model = Abonnement
        fields = [*CHAMPS_ABONNEMENT, 'annuler_reservations']
        read_only_fields = [
            champ for champ in CHAMPS_ABONNEMENT if champ != 'date_fin'
        ]

    def validate(self, attrs):
        interdits = set(self.initial_data) - {'date_fin', 'annuler_reservations'}
        if interdits:
            raise serializers.ValidationError({
                champ: [gettext(
                    "Ce champ n'est pas modifiable : seule la date de fin peut l'être."
                )]
                for champ in sorted(interdits)
            })
        return attrs

    def update(self, instance, validated_data):
        if 'date_fin' not in validated_data:
            return instance
        utilisateur = self.context['request'].user
        try:
            return service_abonnements.modifier_date_fin(
                instance,
                validated_data['date_fin'],
                annuler_reservations=validated_data.get('annuler_reservations'),
                acteur_est_admin=utilisateur.get_role() == 'administrateur',
            )
        except AnnulationAConfirmer as question:
            raise ConfirmationRequise(
                question.message,
                [
                    {
                        'id_reservation': r.id_reservation,
                        'date_reservation': r.date_reservation.isoformat(),
                        'creneau': r.creneau,
                        'statut': r.statut,
                    }
                    for r in question.reservations
                ],
                champ_reponse='annuler_reservations',
            )
        except ErreurMetier as erreur:
            raise _en_erreur_de_validation(erreur)

class EtatMoisSerializer(serializers.Serializer):
    """Situation d'un mois d'abonnement (services/forfaits.py, etat_du_mois), lecture seule."""
    debut = serializers.DateField()
    fin = serializers.DateField()
    lavages_compris = serializers.IntegerField()
    lavages_utilises = serializers.IntegerField()
    lavages_restants = serializers.IntegerField()
    prix_mensuel = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_paye = serializers.DecimalField(max_digits=12, decimal_places=2)
    reste_a_payer = serializers.DecimalField(max_digits=12, decimal_places=2)
    paye = serializers.BooleanField()


class DateDuMoisSerializer(serializers.Serializer):
    """Paramètre de requête facultatif ?date=AAAA-MM-JJ (par défaut : aujourd'hui)."""
    date = serializers.DateField(required=False)
