from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.paiements.models import Paiement, Remboursement, Tarif
from apps.paiements.services import paiements as service_paiements
from apps.reservations.services.exceptions import ErreurMetier


@admin.register(Tarif)
class TarifAdmin(admin.ModelAdmin):
    list_display = ('nom', 'prix', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom',)

    def has_delete_permission(self, request, obj=None):
        # T3 : un tarif se désactive, il ne s'efface pas.
        return False


class PaiementAdminForm(forms.ModelForm):
    """Applique au back-office les mêmes règles que l'API (services/paiements.py)."""

    class Meta:
        model = Paiement
        fields = ['reservation', 'montant', 'mode_paiement', 'date_paiement']

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        try:
            service_paiements.verifier_paiement(
                reservation=donnees['reservation'],
                montant=donnees['montant'],
                date_paiement=donnees.get('date_paiement'),
            )
        except ErreurMetier as erreur:
            raise ValidationError({erreur.champ: erreur.message} if erreur.champ else erreur.message)
        return donnees


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    """
    Saisie manuelle d'un paiement reçu (Réf. 32). L'enregistrement passe par le service, qui
    confirme la réservation si elle était en attente (P4). Un paiement enregistré n'est ni
    modifiable ni supprimable : il fait partie de l'historique financier.
    """
    form = PaiementAdminForm
    list_display = ('id_paiement', 'reservation', 'montant', 'mode_paiement', 'date_paiement')
    list_filter = ('mode_paiement',)
    search_fields = ('reservation__client__utilisateur__username',)
    date_hierarchy = 'date_paiement'

    def save_model(self, request, obj, form, change):
        enregistre = service_paiements.enregistrer_paiement(
            reservation=obj.reservation,
            montant=obj.montant,
            mode_paiement=obj.mode_paiement,
            date_paiement=obj.date_paiement,
        )
        obj.pk = enregistre.pk
        obj.date_paiement = enregistre.date_paiement

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Remboursement)
class RemboursementAdmin(admin.ModelAdmin):
    """
    Consultation seule (décision du 22/12/2026) : un remboursement s'enregistre par l'API, qui
    applique les règles de services/remboursements.py, et ne se modifie ni ne se supprime.
    """
    list_display = ('id_remboursement', 'paiement', 'montant', 'mode', 'date_remboursement')
    list_filter = ('mode',)
    date_hierarchy = 'date_remboursement'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
