from django.db import models

from apps.comptes.models import Client

from .formule_abonnement import FormuleAbonnement
from .type_vehicule import TypeVehicule


class Abonnement(models.Model):
    """
    Abonnement souscrit par un Client (entité ABONNEMENT du MCD v3).
    Relation SOUSCRIT : Client (1) — Abonnement (0..*) ; chaque abonnement appartient
    à un seul client (cardinalité 1,1 côté Abonnement, corrigée lors de la dérivation
    du MLD — voir 06 MERISE).

    Forfait mensuel (décision du 26/12/2026) : la formule et le type de véhicule sont choisis à
    la souscription ; le nombre de lavages, la remise et le prix mensuel qui en découlent sont
    recopiés ici et figés (un changement de formule ou de prix ne touche pas un abonnement
    déjà souscrit). Les mois de l'abonnement se comptent à partir de date_debut.
    """
    id_abonnement = models.BigAutoField(primary_key=True)
    formule = models.ForeignKey(
        FormuleAbonnement, on_delete=models.PROTECT, related_name='abonnements',
    )
    type_vehicule = models.ForeignKey(
        TypeVehicule, on_delete=models.PROTECT, related_name='abonnements',
    )
    lavages_par_mois = models.PositiveSmallIntegerField()
    remise = models.DecimalField(max_digits=5, decimal_places=2)
    prix_mensuel = models.DecimalField(max_digits=10, decimal_places=2)
    date_debut = models.DateField()
    date_fin = models.DateField(
        null=True,
        blank=True,
        help_text="Null tant que l'abonnement est actif (voir P3, diagramme de séquence).",
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='abonnements',
    )

    class Meta:
        db_table = 'abonnement'
        verbose_name = 'Abonnement'
        verbose_name_plural = 'Abonnements'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(lavages_par_mois__gte=1),
                name='abonnement_au_moins_un_lavage',
            ),
            models.CheckConstraint(
                condition=models.Q(prix_mensuel__gte=0), name='abonnement_prix_mensuel_positif',
            ),
        ]

    def __str__(self):
        return f"{self.formule} ({self.type_vehicule}) — {self.client}"