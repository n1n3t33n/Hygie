from django.db.models import ProtectedError
from django.utils.translation import gettext_lazy

from apps.comptes.models.zone import Zone
from apps.comptes.services.exceptions import ErreurMetier

MESSAGE_ZONE_UTILISEE = (
    gettext_lazy("Cette zone ne peut pas être supprimée : des clients y sont encore rattachés.")
)


def lister_zones():
    """Toutes les zones desservies, triées par nom (lecture publique)."""
    return Zone.objects.order_by('nom', 'id_zone')


def supprimer_zone(zone):
    """
    Supprime une zone, sauf si des clients y sont rattachés (Client.zone est en PROTECT).
    Lève ErreurMetier sans champ : conflit d'état, traduit en 409 par la vue.
    """
    if zone.clients.exists():
        raise ErreurMetier(MESSAGE_ZONE_UTILISEE)
    try:
        zone.delete()
    except ProtectedError:
        # Course : un client a été rattaché entre la vérification et la suppression.
        raise ErreurMetier(MESSAGE_ZONE_UTILISEE)
