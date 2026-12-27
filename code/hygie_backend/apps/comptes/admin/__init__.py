from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from apps.comptes.models import Agent, Client, Utilisateur, Zone
from apps.comptes.services import connexion as service_connexion
from apps.comptes.services import telephones as service_telephones
from apps.comptes.services.exceptions import ErreurMetier


def _nom_utilisateur_non_ambigu(username):
    """Règle C3 (services/connexion.py), appliquée aussi dans le back-office."""
    try:
        service_connexion.verifier_nom_utilisateur(username)
    except ErreurMetier as erreur:
        raise forms.ValidationError(erreur.message)
    return username


class UtilisateurCreationForm(UserCreationForm):
    """Création d'un compte dans le back-office : le nom ne doit imiter ni numéro ni e-mail."""

    class Meta(UserCreationForm.Meta):
        model = Utilisateur

    def clean_username(self):
        return _nom_utilisateur_non_ambigu(super().clean_username())


class UtilisateurChangeForm(UserChangeForm):
    """Téléphone saisi dans le back-office : mêmes règles que l'API (services/telephones.py)."""

    class Meta(UserChangeForm.Meta):
        model = Utilisateur

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if 'username' not in self.changed_data:
            return username  # un ancien compte reste modifiable sans être renommé
        return _nom_utilisateur_non_ambigu(username)

    def clean_telephone(self):
        valeur = self.cleaned_data.get('telephone', '')
        if not str(valeur).strip():
            return ''
        try:
            return service_telephones.telephone_valide_et_libre(valeur, self.instance)
        except ErreurMetier as erreur:
            raise forms.ValidationError(erreur.message)


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin, ModelAdmin):
    """Comptes : le téléphone (identifiant de connexion) s'ajoute aux informations du compte."""
    form = UtilisateurChangeForm
    add_form = UtilisateurCreationForm
    change_password_form = AdminPasswordChangeForm
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Informations personnelles', {
            'fields': ('first_name', 'last_name', 'email', 'telephone', 'langue'),
        }),
        ('Permissions', {'fields': (
            'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions',
        )}),
        ('Dates importantes', {'fields': ('last_login', 'date_joined')}),
    )
    list_display = ('username', 'email', 'telephone', 'first_name', 'last_name', 'is_staff')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'telephone')


@admin.register(Zone)
class ZoneAdmin(ModelAdmin):
    list_display = ('nom', 'type_zone')
    list_filter = ('type_zone',)


@admin.register(Client)
class ClientAdmin(ModelAdmin):
    list_display = ('utilisateur', 'utilisateur__telephone', 'zone', 'point_eau_disponible')
    list_filter = ('zone', 'point_eau_disponible')
    list_select_related = ('utilisateur', 'zone')
    search_fields = ('utilisateur__username', 'utilisateur__telephone')


@admin.register(Agent)
class AgentAdmin(ModelAdmin):
    list_display = ('utilisateur', 'utilisateur__telephone', 'role')
    list_filter = ('role',)
    list_select_related = ('utilisateur',)
    search_fields = ('utilisateur__username', 'utilisateur__telephone')