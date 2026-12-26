from django.db import models

from apps.comptes.models import Client

from .type_vehicule import TypeVehicule


class Vehicule(models.Model):
    """
    Véhicule appartenant à un Client (entité VEHICULE du MCD v3).
    Relation POSSEDE : Client (1) — Vehicule (0..*).
    """
    id_vehicule = models.BigAutoField(primary_key=True)
    immatriculation = models.CharField(max_length=20)
    # Décision du 26/12/2026 : le type vient de la table administrable TypeVehicule (plus de
    # liste en dur). PROTECT : un type utilisé se désactive, il ne s'efface pas.
    type_vehicule = models.ForeignKey(
        TypeVehicule,
        on_delete=models.PROTECT,
        related_name='vehicules',
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,  # un véhicule n'a pas de sens sans son propriétaire — à confirmer
        related_name='vehicules',
    )

    class Meta:
        db_table = 'vehicule'
        verbose_name = 'Véhicule'
        verbose_name_plural = 'Véhicules'
        constraints = [
            # Décision V1 (validée le 18/10/2026) : une même plaque ne peut être enregistrée
            # qu'une fois PAR CLIENT. Garde-fou en base ; la normalisation (espaces, majuscules)
            # est faite en amont par services/vehicules.py.
            models.UniqueConstraint(
                fields=['client', 'immatriculation'],
                name='unique_immatriculation_par_client',
            ),
        ]

    def __str__(self):
        return f"{self.immatriculation} ({self.type_vehicule})"