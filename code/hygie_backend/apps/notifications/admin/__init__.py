from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.notifications.models import AppareilNotification, Notification

LONGUEUR_APERCU_JETON = 12


@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    """
    Lecture seule : une notification n'est créée que par les services métier ; la créer ou
    la modifier ici contournerait le push et les règles de lecture.
    """
    list_display = ('id', 'destinataire', 'type', 'titre', 'cree_le', 'lue_le')
    list_filter = ('type', ('lue_le', admin.EmptyFieldListFilter))
    search_fields = ('destinataire__username', 'titre')
    list_select_related = ('destinataire',)
    readonly_fields = ('destinataire', 'type', 'titre', 'message', 'donnees', 'cree_le', 'lue_le')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AppareilNotification)
class AppareilNotificationAdmin(ModelAdmin):
    """
    Lecture, et suppression d'un appareil (il ne recevra plus de push). Le jeton n'est
    montré qu'en abrégé dans la liste.
    """
    list_display = ('utilisateur', 'plateforme', 'apercu_jeton', 'cree_le', 'vu_le')
    list_filter = ('plateforme',)
    search_fields = ('utilisateur__username',)
    list_select_related = ('utilisateur',)
    readonly_fields = ('utilisateur', 'jeton', 'plateforme', 'cree_le', 'vu_le')

    @admin.display(description='Jeton')
    def apercu_jeton(self, appareil):
        return f'{appareil.jeton[:LONGUEUR_APERCU_JETON]}…'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
