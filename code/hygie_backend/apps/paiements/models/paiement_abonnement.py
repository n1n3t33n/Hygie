from django.db import models

from apps.reservations.models import Abonnement

from .moyen_paiement import MoyenPaiement


class PaiementAbonnement(models.Model):
    """
    Paiement reçu pour un mois d'abonnement (forfait mensuel, décision du 26/12/2026).

    Saisi par un administrateur habilité, comme Paiement. Un mois d'abonnement commence à
    debut_periode (date_debut de l'abonnement, puis le même jour les mois suivants) ; il peut
    être réglé en plusieurs fois, sans dépasser le prix mensuel figé sur l'abonnement. Le
    premier paiement d'un mois confirme les lavages compris de ce mois.
    """
    id_paiement_abonnement = models.BigAutoField(primary_key=True)
    abonnement = models.ForeignKey(
        Abonnement,
        on_delete=models.PROTECT,  # historique financier à préserver
        related_name='paiements_mensuels',
    )
    debut_periode = models.DateField(help_text="Premier jour du mois d'abonnement réglé.")
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    mode_paiement = models.ForeignKey(
        MoyenPaiement, to_field='code', db_column='mode_paiement',
        on_delete=models.PROTECT,  # MP3 : un moyen utilisé ne s'efface pas
        related_name='paiements_abonnement',
    )
    date_paiement = models.DateTimeField()

    class Meta:
        db_table = 'paiement_abonnement'
        verbose_name = "Paiement d'abonnement"
        verbose_name_plural = "Paiements d'abonnement"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(montant__gt=0), name='paiement_abonnement_montant_positif',
            ),
        ]
        indexes = [models.Index(fields=['abonnement', 'debut_periode'])]

    def __str__(self):
        return (
            f"Abonnement #{self.abonnement_id}, mois du {self.debut_periode:%d/%m/%Y} — "
            f"{self.montant} FCFA ({self.mode_paiement_id})"
        )
