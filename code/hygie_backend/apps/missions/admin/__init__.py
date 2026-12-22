from django.contrib import admin

from apps.missions.models import Mission, Realise, Tournee


class _LectureSeuleMixin:
    """
    Les missions et tournées ne se créent ni ne se modifient depuis le back-office : cela
    contournerait les règles M1 à M6 (services/). Consultation uniquement.
    """

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class RealiseInline(_LectureSeuleMixin, admin.TabularInline):
    model = Realise
    extra = 0


@admin.register(Tournee)
class TourneeAdmin(_LectureSeuleMixin, admin.ModelAdmin):
    list_display = ('id_tournee', 'date_tournee', 'createur')
    list_filter = ('date_tournee',)
    search_fields = ('createur__utilisateur__username',)
    date_hierarchy = 'date_tournee'


@admin.register(Mission)
class MissionAdmin(_LectureSeuleMixin, admin.ModelAdmin):
    list_display = ('id_mission', 'reservation', 'tournee', 'demarree_le', 'terminee_le')
    list_filter = ('tournee',)
    search_fields = ('reservation__client__utilisateur__username',)
    inlines = [RealiseInline]
    exclude = ('agents',)  # géré via RealiseInline — Django impose ça dès qu'un `through` est défini
