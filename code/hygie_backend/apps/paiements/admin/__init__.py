from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from unfold.admin import ModelAdmin

from apps.paiements.models import MoyenPaiement, Paiement, PaiementAbonnement, Remboursement, Tarif
from apps.paiements.services import paiements as service_paiements
from apps.paiements.services import paiements_abonnement as service_paiements_abonnement
from apps.reservations.services.exceptions import ErreurMetier


@admin.register(Tarif)
class TarifAdmin(ModelAdmin):
    """Catalogue libre (options, suppléments), sans effet sur les montants (26/12/2026)."""
    list_display = ('nom', 'prix', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom',)

    def has_delete_permission(self, request, obj=None):
        # T3 : un tarif se désactive, il ne s'efface pas.
        return False


@admin.register(MoyenPaiement)
class MoyenPaiementAdmin(ModelAdmin):
    """Moyens de paiement affichés au client (MP1 à MP4, services/moyens_paiement.py)."""
    list_display = ('nom', 'code', 'ordre', 'actif')
    list_editable = ('ordre', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom', 'code')

    def get_readonly_fields(self, request, obj=None):
        return ('code',) if obj is not None else ()  # MP3 : le code ne change plus

    def has_delete_permission(self, request, obj=None):
        return False  # MP3 : un moyen se désactive


def _moyens_actifs(formulaire, champ):
    """MP2 : le back-office ne propose que les moyens actifs pour un nouvel enregistrement."""
    formulaire.fields[champ].queryset = MoyenPaiement.objects.filter(actif=True)


class PaiementAdminForm(forms.ModelForm):
    """
    Applique au back-office les mêmes règles que l'API (services/paiements.py). La page de
    saisie est une seule transaction : la réservation est verrouillée dès la vérification, et
    l'enregistrement (save_model) ne peut donc plus échouer sur le plafond.
    """

    class Meta:
        model = Paiement
        fields = ['reservation', 'montant', 'mode_paiement', 'date_paiement']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _moyens_actifs(self, 'mode_paiement')

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        try:
            service_paiements.verifier_paiement(
                reservation=service_paiements.reservation_verrouillee(donnees['reservation']),
                montant=donnees['montant'],
                date_paiement=donnees.get('date_paiement'),
            )
        except ErreurMetier as erreur:
            raise ValidationError({erreur.champ: erreur.message} if erreur.champ else erreur.message)
        return donnees


@admin.register(Paiement)
class PaiementAdmin(ModelAdmin):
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
class RemboursementAdmin(ModelAdmin):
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


class PaiementAbonnementAdminForm(forms.ModelForm):
    """
    Paiement d'un mois d'abonnement : la date indique le mois réglé (n'importe quel jour de ce
    mois d'abonnement). Mêmes règles que l'API (services/paiements_abonnement.py).
    """
    date_periode = forms.DateField(
        label='Mois réglé', help_text="Un jour quelconque du mois d'abonnement payé.",
    )

    class Meta:
        model = PaiementAbonnement
        fields = ['abonnement', 'montant', 'mode_paiement', 'date_paiement']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _moyens_actifs(self, 'mode_paiement')

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        try:
            service_paiements_abonnement.verifier_paiement_abonnement(
                abonnement=service_paiements_abonnement.abonnement_verrouille(donnees['abonnement']),
                date_periode=donnees['date_periode'],
                montant=donnees['montant'],
                date_paiement=donnees.get('date_paiement'),
            )
        except ErreurMetier as erreur:
            raise ValidationError({erreur.champ: erreur.message} if erreur.champ else erreur.message)
        return donnees


@admin.register(PaiementAbonnement)
class PaiementAbonnementAdmin(ModelAdmin):
    """
    Saisie du paiement d'un mois d'abonnement (forfait mensuel, décision du 26/12/2026).
    L'enregistrement passe par le service, qui confirme les lavages compris de ce mois (PA4).
    Ni modifiable ni supprimable : historique financier.
    """
    form = PaiementAbonnementAdminForm
    list_display = (
        'id_paiement_abonnement', 'abonnement', 'debut_periode', 'montant', 'mode_paiement',
        'date_paiement',
    )
    list_filter = ('mode_paiement',)
    search_fields = ('abonnement__client__utilisateur__username',)
    date_hierarchy = 'date_paiement'
    list_select_related = ('abonnement__client__utilisateur', 'abonnement__formule',
                           'abonnement__type_vehicule')

    def save_model(self, request, obj, form, change):
        enregistre = service_paiements_abonnement.enregistrer_paiement_abonnement(
            abonnement=obj.abonnement,
            date_periode=form.cleaned_data['date_periode'],
            montant=obj.montant,
            mode_paiement=obj.mode_paiement,
            date_paiement=obj.date_paiement,
        )
        obj.pk = enregistre.pk
        obj.debut_periode = enregistre.debut_periode
        obj.date_paiement = enregistre.date_paiement

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
