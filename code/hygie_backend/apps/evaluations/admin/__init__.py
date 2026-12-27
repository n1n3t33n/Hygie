from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.evaluations.models import Avis, Signalement
from apps.evaluations.services import avis as service_avis


class _LectureSeule(ModelAdmin):
    """
    Back-office en lecture seule : un signalement ne se crée, ne se modifie et ne se
    supprime pas (E3 à E5) ; passer par l'admin contournerait les règles des services.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Avis)
class AvisAdmin(ModelAdmin):
    """
    Avis en lecture seule, sauf les champs de masquage pour l'utilisateur qui a la permission
    `evaluations.change_avis` (décision du 22/12/2026). Le masquage passe par les services
    pour renseigner la date et le motif comme le fait l'API.
    """
    list_display = ('id_avis', 'mission', 'note', 'masque')
    list_filter = ('note', 'masque')
    search_fields = ('mission__reservation__client__utilisateur__username',)
    fields = (
        'mission', 'note', 'commentaire', 'cree_le', 'modifie_le',
        'masque', 'masque_le', 'motif_masquage',
    )
    readonly_fields = ('mission', 'note', 'commentaire', 'cree_le', 'modifie_le', 'masque_le')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if obj.masque:
            service_avis.masquer_avis(obj, obj.motif_masquage)
        else:
            service_avis.afficher_avis(obj)


@admin.register(Signalement)
class SignalementAdmin(_LectureSeule):
    list_display = ('id_signalement', 'mission', 'type_signalement')
    list_filter = ('type_signalement',)
    search_fields = ('mission__reservation__client__utilisateur__username', 'description')
