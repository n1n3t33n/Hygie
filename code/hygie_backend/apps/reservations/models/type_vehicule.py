from django.db import models
from django.db.models.functions import Lower


class TypeVehicule(models.Model):
    """
    Type de véhicule et prix d'un lavage pour ce type (décision du 26/12/2026).

    Géré dans le back-office, sans aucune valeur dans le code : l'administrateur ajoute,
    renomme ou désactive un type et fixe son prix. Un type est « proposé » aux clients s'il
    est actif et a un prix ; un prix vide signifie « à définir » (type créé avant d'être
    tarifé, ou repris d'une version antérieure). Le montant d'une réservation est calculé
    à partir de ce prix puis figé sur la réservation.
    """
    id_type_vehicule = models.BigAutoField(primary_key=True)
    nom = models.CharField(max_length=50)
    prix = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Prix d'un lavage en FCFA. Vide : à définir, le type n'est pas réservable.",
    )
    actif = models.BooleanField(default=True)

    class Meta:
        db_table = 'type_vehicule'
        verbose_name = 'Type de véhicule'
        verbose_name_plural = 'Types de véhicule'
        ordering = ['nom']
        constraints = [
            models.UniqueConstraint(Lower('nom'), name='type_vehicule_nom_unique_insensible_casse'),
            models.CheckConstraint(
                condition=models.Q(prix__isnull=True) | models.Q(prix__gt=0),
                name='type_vehicule_prix_positif',
            ),
        ]

    def __str__(self):
        return self.nom

    @property
    def est_propose(self):
        """Visible et réservable par un client : actif et tarifé."""
        return self.actif and self.prix is not None
