"""
Tournées et missions dans le back-office (Réf. 58, règle B2 de back_office/services/acces.py).

  - Chef d'équipe : crée ses tournées, y planifie les réservations confirmées et choisit les
    agents (missions de ses tournées seulement), avec les règles M1 à M4 des services : les
    formulaires vérifient sans rien écrire, puis l'enregistrement passe par le service, qui
    refait les contrôles sous verrou et prévient le Client et les agents ;
  - Administrateur : consultation, selon ses permissions Django (missions.view_*). Créer ou
    modifier une tournée est réservé au Chef d'équipe (M1, RG8).
"""
from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.utils import timezone
from unfold.admin import ModelAdmin, TabularInline
from unfold.widgets import UnfoldAdminSelect2MultipleWidget

from apps.back_office.services import acces
from apps.comptes.models import Agent
from apps.missions.models import Mission, Realise, StatutMission, Tournee
from apps.missions.services import missions as service_missions
from apps.missions.services import planification as service_planification
from apps.missions.services import tournees as service_tournees
from apps.reservations.services.exceptions import ErreurMetier

# Les services nomment « agents » le champ que le formulaire appelle « equipe » (le nom
# « agents » est celui du lien many-to-many, que l'admin ne permet pas d'éditer directement).
CHAMPS_DU_FORMULAIRE = {'agents': 'equipe'}


def _en_erreur_de_formulaire(erreur):
    champ = CHAMPS_DU_FORMULAIRE.get(erreur.champ, erreur.champ)
    return ValidationError({champ: erreur.message} if champ else erreur.message)


def _chef(request):
    return request.user.agent


def _avec_chef(formulaire, request):
    """Formulaire qui connaît le Chef d'équipe connecté (acteur des règles M1 à M4)."""

    class AvecChef(formulaire):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, chef=_chef(request), **kwargs)

    return AvecChef


class _LectureSeuleMixin:
    """Consultation seule : passer par l'admin contournerait les règles M1 à M6 (services/)."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class _AccesChefMixin:
    """B2 : le Chef d'équipe voit le module et ses propres objets, sans permission Django."""

    def has_module_permission(self, request):
        return acces.est_chef_equipe(request.user) or super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        if acces.est_chef_equipe(request.user):
            return obj is None or self.get_queryset(request).filter(pk=obj.pk).exists()
        return super().has_view_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False


class RealiseInline(_LectureSeuleMixin, TabularInline):
    model = Realise
    extra = 0
    verbose_name = 'Agent affecté'
    verbose_name_plural = 'Agents affectés'

    def has_view_permission(self, request, obj=None):
        return acces.est_chef_equipe(request.user) or super().has_view_permission(request, obj)


class TourneeAdminForm(forms.ModelForm):
    """M1 : le Chef d'équipe connecté est le créateur ; la date est au plus tôt aujourd'hui."""

    class Meta:
        model = Tournee
        fields = ['date_tournee']

    def __init__(self, *args, chef=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.chef = chef

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        try:
            service_tournees.verifier_tournee(
                createur=self.chef, date_tournee=donnees['date_tournee'],
            )
        except ErreurMetier as erreur:
            raise _en_erreur_de_formulaire(erreur)
        return donnees


@admin.register(Tournee)
class TourneeAdmin(_AccesChefMixin, ModelAdmin):
    form = TourneeAdminForm
    list_display = ('id_tournee', 'date_tournee', 'createur', 'nombre_missions')
    list_filter = ('date_tournee',)
    search_fields = ('createur__utilisateur__username',)
    date_hierarchy = 'date_tournee'
    list_select_related = ('createur__utilisateur',)

    @admin.display(description='Missions', ordering='nombre_de_missions')
    def nombre_missions(self, tournee):
        return tournee.nombre_de_missions

    def get_queryset(self, request):
        if acces.est_chef_equipe(request.user):
            tournees = service_tournees.tournees_accessibles(request.user)
        else:
            tournees = super().get_queryset(request)
        return tournees.annotate(nombre_de_missions=Count('missions'))

    def get_fields(self, request, obj=None):
        return ('date_tournee', 'createur') if obj is not None else ('date_tournee',)

    def get_readonly_fields(self, request, obj=None):
        return ('date_tournee', 'createur') if obj is not None else ()

    def get_form(self, request, obj=None, **kwargs):
        formulaire = super().get_form(request, obj, **kwargs)
        return _avec_chef(formulaire, request) if obj is None else formulaire

    def has_add_permission(self, request):
        return acces.est_chef_equipe(request.user)  # M1

    def has_change_permission(self, request, obj=None):
        return False  # une tournée n'a que sa date, fixée à la création

    def save_model(self, request, obj, form, change):
        cree = service_tournees.creer_tournee(
            createur=_chef(request), date_tournee=form.cleaned_data['date_tournee'],
        )
        obj.pk = cree.pk
        obj.createur = cree.createur


class _ChoixReservation(forms.ModelChoiceField):
    """Libellé utile pour planifier : date, créneau, zone, véhicule et client."""

    def label_from_instance(self, reservation):
        return (
            f"#{reservation.pk} · {reservation.date_reservation:%d/%m/%Y} "
            f"{reservation.get_creneau_display()} · {reservation.zone or 'zone ?'} · "
            f"{reservation.type_vehicule} · {reservation.client}"
        )


class MissionAdminForm(forms.ModelForm):
    """
    Création (M2, M3) : tournée du Chef, réservation confirmée sans mission, agents. Modification
    (M4) : seuls les agents changent, tant que la mission n'est pas démarrée.
    """
    equipe = forms.ModelMultipleChoiceField(
        label='Agents', queryset=Agent.objects.none(), widget=UnfoldAdminSelect2MultipleWidget,
        help_text="Au moins un agent, libre sur ce créneau (règle M3).",
    )

    class Meta:
        model = Mission
        fields = ['tournee', 'reservation']
        field_classes = {'reservation': _ChoixReservation}

    def __init__(self, *args, chef=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.chef = chef
        self.fields['equipe'].queryset = (
            Agent.objects.filter(utilisateur__is_active=True).select_related('utilisateur')
            .order_by('utilisateur__last_name', 'utilisateur__first_name', 'pk')
        )
        if self.instance.pk is not None:
            self.fields['equipe'].initial = list(self.instance.agents.all())
            return
        aujourd_hui = timezone.localdate()
        self.fields['tournee'].queryset = service_tournees.tournees_accessibles(
            chef.utilisateur,
        ).filter(date_tournee__gte=aujourd_hui)
        self.fields['reservation'].queryset = service_planification.reservations_sans_mission(
            aujourd_hui,
        )

    def clean(self):
        donnees = super().clean()
        if self.errors:
            return donnees
        agents = list(donnees['equipe'])
        try:
            if self.instance.pk is None:
                service_missions.verifier_creation(
                    chef=self.chef, tournee=donnees['tournee'],
                    reservation=donnees['reservation'], agents=agents,
                )
            elif 'equipe' in self.changed_data:
                service_missions.verifier_modification_agents(
                    self.instance, chef=self.chef, agents=agents,
                )
        except ErreurMetier as erreur:
            raise _en_erreur_de_formulaire(erreur)
        return donnees


@admin.register(Mission)
class MissionAdmin(_AccesChefMixin, ModelAdmin):
    list_display = ('id_mission', 'reservation', 'tournee', 'etat', 'demarree_le', 'terminee_le')
    list_filter = ('tournee__date_tournee',)
    search_fields = ('reservation__client__utilisateur__username',)
    list_select_related = ('tournee', 'reservation__client__utilisateur')
    inlines = [RealiseInline]
    exclude = ('agents',)  # géré via RealiseInline — Django impose ça dès qu'un `through` est défini

    @admin.display(description='État')
    def etat(self, mission):
        return StatutMission(mission.statut).label

    def get_queryset(self, request):
        if acces.est_chef_equipe(request.user):
            return service_missions.missions_accessibles(request.user)
        return super().get_queryset(request)

    def _peut_modifier(self, request, mission):
        """M4 : le Chef de la tournée, tant que la mission n'est pas démarrée."""
        return (
            acces.est_chef_equipe(request.user)
            and mission.tournee.createur_id == request.user.agent.pk
            and mission.demarree_le is None
        )

    def has_add_permission(self, request):
        return acces.est_chef_equipe(request.user)  # M2

    def has_change_permission(self, request, obj=None):
        if obj is None:
            return acces.est_chef_equipe(request.user)
        return self._peut_modifier(request, obj)

    def get_form(self, request, obj=None, **kwargs):
        if obj is not None and not self._peut_modifier(request, obj):
            return super().get_form(request, obj, **kwargs)
        kwargs['form'] = MissionAdminForm
        return _avec_chef(super().get_form(request, obj, **kwargs), request)

    def get_fields(self, request, obj=None):
        if obj is None:
            return ('tournee', 'reservation', 'equipe')
        if self._peut_modifier(request, obj):
            return ('tournee', 'reservation', 'equipe', 'demarree_le', 'terminee_le')
        return ('tournee', 'reservation', 'demarree_le', 'terminee_le')

    def get_readonly_fields(self, request, obj=None):
        return () if obj is None else ('tournee', 'reservation', 'demarree_le', 'terminee_le')

    def get_inlines(self, request, obj):
        return [] if obj is None else self.inlines

    def save_model(self, request, obj, form, change):
        agents = list(form.cleaned_data['equipe'])
        if not change:
            cree = service_missions.creer_mission(
                chef=_chef(request), tournee=form.cleaned_data['tournee'],
                reservation=form.cleaned_data['reservation'], agents=agents,
            )
            obj.pk = cree.pk
        elif 'equipe' in form.changed_data:
            service_missions.modifier_agents(obj, chef=_chef(request), agents=agents)

    def save_related(self, request, form, formsets, change):
        """
        Les agents sont enregistrés par le service (save_model) ; l'inline, en lecture seule,
        n'enregistre rien. Le journal de l'admin lit tout de même ce que chaque inline a fait.
        """
        for formset in formsets:
            formset.new_objects, formset.changed_objects, formset.deleted_objects = [], [], []
