from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.missions.models import Mission


class Avis(models.Model):
    """
    Avis déposé par le Client sur une Mission terminée (entité AVIS du MCD v3).
    Relation : Mission (1) — Avis (0..1), OneToOneField (07 UML, diagramme de classes v2).

    RG9 : une notation ne peut être déposée qu'après que la mission soit "terminée"
    (mission.terminee_le ≠ null). Non contraignable en CHECK SQL classique (référence un
    champ d'une autre table) — à faire respecter côté service applicatif (09 Backend
    Django : "aucune logique métier dans les views"), pas ici au niveau du modèle.
    """
    id_avis = models.BigAutoField(primary_key=True)
    mission = models.OneToOneField(
        Mission,
        on_delete=models.PROTECT,  # historique de satisfaction à préserver — à confirmer
        related_name='avis',
    )
    note = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    # Non marqué optionnel en UML, mais assomption : un client peut noter sans commenter.
    commentaire = models.TextField(blank=True)
    # Décision du 22/12/2026 : l'avis est modifiable 48 h par son auteur. Pour les avis
    # antérieurs à cette décision, la date de création est la fin de leur mission (migration
    # 0004), pour ne pas leur rouvrir 48 h de modification.
    cree_le = models.DateTimeField(default=timezone.now, editable=False)
    modifie_le = models.DateTimeField(null=True, blank=True, editable=False)
    # Modération (décision du 22/12/2026) : un avis masqué n'est plus visible des agents.
    masque = models.BooleanField(default=False)
    masque_le = models.DateTimeField(null=True, blank=True, editable=False)
    motif_masquage = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'avis'
        verbose_name = 'Avis'
        verbose_name_plural = 'Avis'

    def __str__(self):
        return f"Avis #{self.id_avis} — {self.note}/5 ({self.mission})"