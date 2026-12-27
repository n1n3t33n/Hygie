from django.contrib.auth.password_validation import validate_password as _valider_politique_mdp
from django.db import IntegrityError, transaction
from django.utils.translation import gettext
from rest_framework import serializers

from apps.comptes.models.utilisateur import Langue, Utilisateur
from apps.comptes.services import connexion as service_connexion
from apps.comptes.services import emails as service_emails
from apps.comptes.services import telephones as service_telephones
from apps.comptes.services.exceptions import ErreurMetier


class CompteMixin(serializers.Serializer):
    """
    Champs d'authentification communs à toute création de compte (Client,
    Agent, Administrateur) — portés par Utilisateur, pas par le profil
    métier. Centralise la validation d'unicité du username et la création
    de l'Utilisateur, pour que les trois serializers restent cohérents.

    Ces 4 champs sont en write_only : Client/Agent/Administrateur n'ont pas
    ces attributs directement (ils vivent sur instance.utilisateur), donc
    DRF ne peut pas les relire automatiquement sur l'objet retourné par
    create(). to_representation() les réinjecte manuellement en lecture.

    Exclusivité des profils garantie par construction : ce mixin ne crée
    JAMAIS de profil sur un Utilisateur existant, uniquement sur un
    Utilisateur fraîchement créé dans le même appel.
    """
    username = serializers.CharField(max_length=150, write_only=True)
    password = serializers.CharField(write_only=True)
    email = serializers.EmailField(required=False, allow_blank=True, default='', write_only=True)
    nom = serializers.CharField(max_length=150, write_only=True)
    prenom = serializers.CharField(max_length=150, write_only=True)

    def validate_username(self, value):
        if Utilisateur.objects.filter(username=value).exists():
            raise serializers.ValidationError(gettext("Ce nom d'utilisateur est déjà pris."))
        try:
            service_connexion.verifier_nom_utilisateur(value)
        except ErreurMetier as erreur:
            raise serializers.ValidationError(erreur.message)
        return value

    def validate_email(self, value):
        """Adresse unique, insensible à la casse (services/emails.py)."""
        try:
            service_emails.verifier_email_disponible(value)
        except ErreurMetier as erreur:
            raise serializers.ValidationError(erreur.message)
        return service_emails.normaliser_email(value)

    def validate_password(self, value):
        _valider_politique_mdp(value)
        return value

    def _creer_utilisateur(self, validated_data):
        """
        Retire les champs d'authentification de validated_data et crée l'Utilisateur. Si deux
        inscriptions simultanées prennent la même adresse ou le même numéro, la contrainte en
        base tranche (savepoint : la transaction englobante reste utilisable).
        """
        try:
            with transaction.atomic():
                return Utilisateur.objects.create_user(
                    username=validated_data.pop('username'),
                    email=validated_data.pop('email', ''),
                    password=validated_data.pop('password'),
                    last_name=validated_data.pop('nom'),
                    first_name=validated_data.pop('prenom'),
                    telephone=validated_data.pop('telephone', ''),
                    langue=validated_data.pop('langue', Langue.FRANCAIS),
                )
        except IntegrityError as erreur:
            refus = service_telephones.erreur_d_unicite(erreur)
            raise serializers.ValidationError({refus.champ: [refus.message]})

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['username'] = instance.utilisateur.username
        data['email'] = instance.utilisateur.email
        data['nom'] = instance.utilisateur.last_name
        data['prenom'] = instance.utilisateur.first_name
        return data


class TelephoneObligatoireMixin(serializers.Serializer):
    """
    Téléphone obligatoire à la création d'un compte Client ou Agent (règles T1 à T3 de
    services/telephones.py) ; il est enregistré sur l'Utilisateur, au format +225.
    """
    telephone = serializers.CharField(max_length=30, write_only=True)

    def validate_telephone(self, value):
        try:
            return service_telephones.telephone_valide_et_libre(value)
        except ErreurMetier as erreur:
            raise serializers.ValidationError(erreur.message)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['telephone'] = instance.utilisateur.telephone
        return data


class TelephoneModifiableMixin(serializers.Serializer):
    """
    Téléphone d'un compte existant, modifiable par l'Administrateur (gestion des
    utilisateurs) : mêmes règles qu'à la création, appliquées par services/telephones.py.
    """
    telephone = serializers.CharField(source='utilisateur.telephone', max_length=30, required=False)

    def update(self, instance, validated_data):
        nouveau = validated_data.pop('utilisateur', {}).get('telephone')
        with transaction.atomic():
            if nouveau is not None:
                try:
                    service_telephones.changer_telephone(instance.utilisateur, nouveau)
                except ErreurMetier as erreur:
                    raise serializers.ValidationError({erreur.champ: [erreur.message]})
            return super().update(instance, validated_data)

class ProfilDetailMixin(serializers.Serializer):
    """
    Champs d'authentification en lecture seule pour les serializers de
    consultation/modification d'un profil déjà existant (liste, détail,
    PATCH) — symétrique à CompteMixin, mais on n'autorise pas de changer
    username/email/nom/prénom via ces vues (hors périmètre de cette étape).
    """
    username = serializers.CharField(source='utilisateur.username', read_only=True)
    email = serializers.EmailField(source='utilisateur.email', read_only=True)
    nom = serializers.CharField(source='utilisateur.last_name', read_only=True)
    prenom = serializers.CharField(source='utilisateur.first_name', read_only=True)
    is_active = serializers.BooleanField(source='utilisateur.is_active', read_only=True)