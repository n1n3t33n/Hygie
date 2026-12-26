from django.utils.translation import gettext

from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from apps.reservations.api_erreurs import ConflitMetier
from apps.reservations.services.exceptions import ErreurMetier


class PaginationEvaluations(PageNumberPagination):
    """Pagination des listes d'avis et de signalements (aucune pagination globale)."""
    page_size = 20


def appliquer_service(fonction, *args, **kwargs):
    """
    Appelle un service et traduit son ErreurMetier : rattachée à un champ -> 400 sur ce champ,
    sinon -> 409 (conflit d'état).
    """
    try:
        return fonction(*args, **kwargs)
    except ErreurMetier as erreur:
        if erreur.champ:
            raise ValidationError({erreur.champ: [erreur.message]})
        raise ConflitMetier(erreur.message)


def filtre_mission(queryset, parametres):
    """Filtre facultatif ?mission=<id> ; 400 si la valeur n'est pas numérique."""
    valeur = parametres.get('mission')
    if not valeur:
        return queryset
    if not valeur.isdecimal():
        raise ValidationError({'mission': [gettext(
            "Valeur invalide : un identifiant numérique est attendu."
        )]})
    return queryset.filter(mission_id=int(valeur))
