from django.contrib import admin

from apps.evaluations.models import Avis, Signalement


class _LectureSeule(admin.ModelAdmin):
    """
    Back-office en lecture seule : un avis ou un signalement ne se crée, ne se modifie et ne se
    supprime pas (E1 à E5) ; passer par l'admin contournerait les règles des services.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Avis)
class AvisAdmin(_LectureSeule):
    list_display = ('id_avis', 'mission', 'note')
    list_filter = ('note',)
    search_fields = ('mission__reservation__client__utilisateur__username',)


@admin.register(Signalement)
class SignalementAdmin(_LectureSeule):
    list_display = ('id_signalement', 'mission', 'type_signalement')
    list_filter = ('type_signalement',)
    search_fields = ('mission__reservation__client__utilisateur__username', 'description')
