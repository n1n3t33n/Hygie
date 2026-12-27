from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from unfold.admin import ModelAdmin

from apps.reservations.models import (
    Abonnement, FormuleAbonnement, Reservation, TypeVehicule, Vehicule,
)
from apps.reservations.services import abonnements as service_abonnements
from apps.reservations.services import reservations as service_reservations
from apps.reservations.services import formules as regles_formules
from apps.reservations.services import types_vehicule as regles_types
from apps.reservations.services.exceptions import ErreurMetier


def _en_erreur_de_formulaire(erreur):
    return ValidationError({erreur.champ: erreur.message} if erreur.champ else erreur.message)


class TypeVehiculeAdminForm(forms.ModelForm):
    """Mêmes règles que l'API (services/types_vehicule.py)."""

    class Meta:
        model = TypeVehicule
        fields = ['nom', 'prix', 'actif']

    def clean_prix(self):
        try:
            return regles_types.valider_prix(self.cleaned_data.get('prix'))
        except ErreurMetier as erreur:
            raise ValidationError(erreur.message)


@admin.register(TypeVehicule)
class TypeVehiculeAdmin(ModelAdmin):
    """Types de véhicule et prix d'un lavage (décision du 26/12/2026)."""
    form = TypeVehiculeAdminForm
    list_display = ('nom', 'prix', 'actif', 'propose')
    list_editable = ('prix', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom',)

    @admin.display(boolean=True, description='Proposé aux clients')
    def propose(self, obj):
        return obj.est_propose

    def has_delete_permission(self, request, obj=None):
        # TV3 : un type se désactive, il ne s'efface pas.
        return False


class FormuleAbonnementAdminForm(forms.ModelForm):
    """Mêmes règles que l'API (services/formules.py)."""

    class Meta:
        model = FormuleAbonnement
        fields = ['nom', 'description', 'lavages_par_mois', 'remise', 'actif']

    def clean_lavages_par_mois(self):
        try:
            return regles_formules.valider_lavages_par_mois(self.cleaned_data['lavages_par_mois'])
        except ErreurMetier as erreur:
            raise ValidationError(erreur.message)

    def clean_remise(self):
        try:
            return regles_formules.valider_remise(self.cleaned_data['remise'])
        except ErreurMetier as erreur:
            raise ValidationError(erreur.message)


@admin.register(FormuleAbonnement)
class FormuleAbonnementAdmin(ModelAdmin):
    """Formules d'abonnement (forfait mensuel, décision du 26/12/2026)."""
    form = FormuleAbonnementAdminForm
    list_display = ('nom', 'lavages_par_mois', 'remise', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom',)

    def has_delete_permission(self, request, obj=None):
        # F4 : une formule se désactive, elle ne s'efface pas.
        return False


@admin.register(Vehicule)
class VehiculeAdmin(ModelAdmin):
    list_display = ('immatriculation', 'type_vehicule', 'client')
    list_filter = ('type_vehicule',)
    search_fields = ('immatriculation', 'client__utilisateur__username')
    list_select_related = ('type_vehicule', 'client__utilisateur')


class AbonnementAdminForm(forms.ModelForm):
    """Souscription depuis le back-office : mêmes règles que l'API (services/abonnements.py)."""

    class Meta:
        model = Abonnement
        fields = ['client', 'formule', 'type_vehicule', 'date_debut', 'date_fin']

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        if self.instance.pk is not None:
            return self._verifier_fin(donnees)
        try:
            service_abonnements.verifier_souscription(
                client=donnees['client'],
                formule=donnees['formule'],
                type_vehicule=donnees['type_vehicule'],
                date_debut=donnees['date_debut'],
                date_fin=donnees.get('date_fin'),
            )
        except ErreurMetier as erreur:
            raise _en_erreur_de_formulaire(erreur)
        return donnees

    def _verifier_fin(self, donnees):
        """Modification : seule la date de fin change (A1), avec les règles du service."""
        if 'date_fin' not in self.changed_data:
            return donnees
        try:
            service_abonnements.verifier_fin_par_administrateur(
                Abonnement.objects.get(pk=self.instance.pk), donnees.get('date_fin'),
            )
        except ErreurMetier as erreur:
            raise _en_erreur_de_formulaire(erreur)
        return donnees


@admin.register(Abonnement)
class AbonnementAdmin(ModelAdmin):
    """
    À la création, l'abonnement est souscrit par le service, qui fige le nombre de lavages, la
    remise et le prix mensuel. Ensuite, seule la date de fin reste modifiable ici, par le service
    (A1, A2) ; tant que des réservations restent prévues après la nouvelle fin, elle est refusée.
    """
    form = AbonnementAdminForm
    list_display = (
        'client', 'formule', 'type_vehicule', 'prix_mensuel', 'date_debut', 'date_fin',
    )
    list_filter = ('formule', 'type_vehicule')
    search_fields = ('client__utilisateur__username',)
    list_select_related = ('client__utilisateur', 'formule', 'type_vehicule')
    VALEURS_FIGEES = ('lavages_par_mois', 'remise', 'prix_mensuel')

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return self.VALEURS_FIGEES
        return ('client', 'formule', 'type_vehicule', 'date_debut', *self.VALEURS_FIGEES)

    def save_model(self, request, obj, form, change):
        if change:
            if 'date_fin' in form.changed_data:
                service_abonnements.modifier_date_fin(
                    Abonnement.objects.get(pk=obj.pk), obj.date_fin,
                    annuler_reservations=False, acteur_est_admin=True,
                )
            return
        cree = service_abonnements.creer_abonnement(
            client=obj.client,
            formule=obj.formule,
            type_vehicule=obj.type_vehicule,
            date_debut=obj.date_debut,
            date_fin=obj.date_fin,
        )
        obj.pk = cree.pk
        for champ in self.VALEURS_FIGEES:
            setattr(obj, champ, getattr(cree, champ))


def _appliquer(modeladmin, request, reservations, transition, libelle):
    """Applique une transition du service à chaque réservation choisie, refus compris."""
    reussies = 0
    for reservation in reservations:
        try:
            transition(reservation)
            reussies += 1
        except ErreurMetier as erreur:
            modeladmin.message_user(
                request, f"Réservation #{reservation.pk} : {erreur.message}", messages.ERROR,
            )
    if reussies:
        modeladmin.message_user(request, f"{reussies} réservation(s) {libelle}.", messages.SUCCESS)


@admin.register(Reservation)
class ReservationAdmin(ModelAdmin):
    """
    Les réservations sont créées par les clients depuis l'application (le montant y est calculé
    puis figé) : pas de création ici, et la fiche est en lecture seule. Les changements d'état
    passent par les actions, qui appliquent les règles du service (RG4, confirmation, fin).
    """
    list_display = (
        'id_reservation', 'client', 'date_reservation', 'creneau', 'type_vehicule', 'montant',
        'statut',
    )
    list_filter = ('statut', 'creneau', 'type_vehicule')
    search_fields = ('client__utilisateur__username',)
    date_hierarchy = 'date_reservation'
    list_select_related = ('client__utilisateur', 'type_vehicule')
    actions = ('confirmer', 'annuler', 'terminer')

    def get_readonly_fields(self, request, obj=None):
        return [champ.name for champ in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    @admin.action(description='Confirmer les réservations choisies', permissions=['change'])
    def confirmer(self, request, queryset):
        _appliquer(self, request, queryset, service_reservations.confirmer_reservation, 'confirmée(s)')

    @admin.action(description='Annuler les réservations choisies', permissions=['change'])
    def annuler(self, request, queryset):
        _appliquer(
            self, request, queryset,
            lambda r: service_reservations.annuler_reservation(r, acteur_est_admin=True),
            'annulée(s)',
        )

    @admin.action(description='Terminer les réservations choisies', permissions=['change'])
    def terminer(self, request, queryset):
        _appliquer(self, request, queryset, service_reservations.terminer_reservation, 'terminée(s)')
