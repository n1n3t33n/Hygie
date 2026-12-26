from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.paiements.models.moyen_paiement import MoyenPaiement
from apps.paiements.models.paiement import Paiement


class Remboursement(models.Model):
    """
    Remboursement d'un paiement (décision du 22/12/2026, validée par le propriétaire du projet).

    Le remboursement est effectué à la main par Hygie (Wave, Orange Money, MTN Money), hors
    application : l'Administrateur l'ENREGISTRE ici pour que l'historique et les statistiques
    restent justes. Entité distincte plutôt qu'un paiement de montant négatif, afin de garder
    Paiement.montant > 0. Un remboursement n'est ni modifiable ni supprimable (traçabilité).
    """
    id_remboursement = models.BigAutoField(primary_key=True)
    paiement = models.ForeignKey(
        Paiement,
        on_delete=models.PROTECT,  # historique financier à préserver
        related_name='remboursements',
    )
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    mode = models.ForeignKey(
        MoyenPaiement, to_field='code', db_column='mode',
        on_delete=models.PROTECT,  # MP3 : un moyen utilisé ne s'efface pas
        related_name='remboursements',
    )
    date_remboursement = models.DateTimeField(default=timezone.now)
    motif = models.CharField(max_length=500)
    enregistre_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='remboursements_enregistres',
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'remboursement'
        verbose_name = 'Remboursement'
        verbose_name_plural = 'Remboursements'
        constraints = [
            models.CheckConstraint(
                condition=Q(montant__gt=0), name='remboursement_montant_positif',
            ),
        ]

    def __str__(self):
        return f"Remboursement #{self.id_remboursement} — {self.montant} FCFA ({self.mode_id})"
