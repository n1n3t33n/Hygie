from django.db import models


class MoyenPaiement(models.Model):
    """
    Moyen de paiement accepté (décision du 25/12/2026 : paiement hors application, le mobile
    affiche le montant et les moyens de payer, configurables dans le back-office). Remplace
    la liste fixe Wave / Orange Money / MTN Money : l'Administrateur ajoute, renomme, ordonne
    ou désactive les moyens (par exemple « Espèces »), rien n'est écrit dans le code.

    `code` est l'identifiant stable utilisé par les paiements, paiements d'abonnement et
    remboursements (colonne mode_paiement / mode) : il ne change plus après la création.
    Règles MP1 à MP4 : services/moyens_paiement.py.
    """
    id_moyen_paiement = models.BigAutoField(primary_key=True)
    code = models.SlugField(
        max_length=20, unique=True,
        help_text="Identifiant stable (lettres minuscules, chiffres, tirets), ex. « wave » ; "
                  "non modifiable après la création.",
    )
    nom = models.CharField(max_length=60, unique=True)
    instructions = models.TextField(
        blank=True,
        help_text="Affiché au client : comment payer (numéro, bénéficiaire, référence à indiquer).",
    )
    ordre = models.PositiveSmallIntegerField(default=0, help_text="Ordre d'affichage (croissant).")
    actif = models.BooleanField(default=True)

    class Meta:
        db_table = 'moyen_paiement'
        ordering = ['ordre', 'nom']
        verbose_name = 'Moyen de paiement'
        verbose_name_plural = 'Moyens de paiement'

    def __str__(self):
        return self.nom
