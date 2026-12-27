from django.db import models
from django.db.models.functions import Lower


class FormuleAbonnement(models.Model):
    """
    Formule d'abonnement (décision du 26/12/2026), gérée dans le back-office.

    Forfait mensuel : lavages_par_mois lavages compris, au prix du type de véhicule diminué de
    la remise. Exemple : 4 lavages par mois, remise 15 %, berline à 5 000 FCFA donne un forfait
    de 4 × 5 000 × 0,85 = 17 000 FCFA par mois. Les valeurs sont recopiées sur l'abonnement à
    la souscription : modifier une formule ne change pas les abonnements déjà souscrits.
    """
    id_formule = models.BigAutoField(primary_key=True)
    nom = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    lavages_par_mois = models.PositiveSmallIntegerField()
    remise = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Remise en % sur le prix des lavages compris (0 à moins de 100).",
    )
    actif = models.BooleanField(default=True)

    class Meta:
        db_table = 'formule_abonnement'
        verbose_name = "Formule d'abonnement"
        verbose_name_plural = "Formules d'abonnement"
        constraints = [
            models.UniqueConstraint(Lower('nom'), name='formule_nom_unique_insensible_casse'),
            models.CheckConstraint(
                condition=models.Q(lavages_par_mois__gte=1), name='formule_au_moins_un_lavage',
            ),
            models.CheckConstraint(
                condition=models.Q(remise__gte=0, remise__lt=100), name='formule_remise_valide',
            ),
        ]

    def __str__(self):
        return self.nom
