from django.conf import settings
from django.db import models


class CodeReinitialisation(models.Model):
    """
    Code à 6 chiffres envoyé par e-mail pour réinitialiser un mot de passe oublié
    (décision validée du 22/12/2026). Le code n'est jamais stocké en clair : seul son
    hachage l'est. Règles (durée, tentatives, plafond horaire) : services/reinitialisation.py.
    """
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='codes_reinitialisation',
    )
    code_hache = models.CharField(max_length=128)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    tentatives = models.PositiveSmallIntegerField(default=0)
    utilise_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'code_reinitialisation'
        verbose_name = 'Code de réinitialisation'
        verbose_name_plural = 'Codes de réinitialisation'
        indexes = [models.Index(fields=['utilisateur', '-cree_le'])]

    def __str__(self):
        return f'Code de {self.utilisateur_id} ({self.cree_le:%d/%m/%Y %H:%M})'
