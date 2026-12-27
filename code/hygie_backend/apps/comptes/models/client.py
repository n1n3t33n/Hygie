from django.conf import settings
from django.db import models

from .zone import Zone


class Client(models.Model):
    """
    Profil métier Client (entité CLIENT du MCD v3), lié 1-1 à un Utilisateur (authentification).

    Écart volontaire par rapport au MPD d'origine : celui-ci prévoyait id_client comme clé
    autonome (BigAutoField indépendant). Ici, la clé primaire de Client EST la clé étrangère
    vers Utilisateur (OneToOneField en primary_key=True) : un Client ne peut pas exister sans
    Utilisateur associé. Cohérent avec la décision "profils Client/Agent liés en 1-1" prise
    pour l'architecture Django — fonctionnellement équivalent à l'origine (identifiant unique
    BigInt), juste porté par la relation plutôt que par une colonne séparée.

    nom/prénom : portés par Utilisateur.last_name / Utilisateur.first_name (hérités
    d'AbstractUser), volontairement pas dupliqués ici. Le téléphone aussi est porté par
    l'Utilisateur depuis le 26/12/2026 (un numéro = un compte, connexion par téléphone).
    """
    utilisateur = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='client',
    )
    # Cardinalité MCD : 1 Zone -- 0..* Client => chaque Client a exactement 1 Zone (FK obligatoire).
    zone = models.ForeignKey(
        Zone,
        on_delete=models.PROTECT,  # empêche de supprimer une Zone qui a encore des Clients
        related_name='clients',
    )
    point_eau_disponible = models.BooleanField(
        default=False,
        help_text="RG1 : un point d'eau accessible est requis pour pouvoir réserver.",
    )
    # Dernier lieu de lavage mémorisé (décision du 22/12/2026) : pré-remplit la prochaine
    # réservation. Chaque réservation garde sa propre copie du lieu (app reservations).
    repere = models.CharField(
        max_length=500, blank=True, default='',
        help_text="Repère du lieu de lavage : rue, portail, bâtiment, point connu...",
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        db_table = 'client'
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'
        constraints = [
            # Position GPS : les deux coordonnées ou aucune, dans les bornes terrestres.
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True, longitude__isnull=True)
                    | models.Q(
                        latitude__gte=-90, latitude__lte=90,
                        longitude__gte=-180, longitude__lte=180,
                    )
                ),
                name='client_coordonnees_coherentes',
            ),
        ]

    def __str__(self):
        return self.utilisateur.get_full_name() or self.utilisateur.username