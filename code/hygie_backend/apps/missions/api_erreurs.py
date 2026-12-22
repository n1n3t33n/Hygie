from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.reservations.api_erreurs import ConflitMetier

from .services.exceptions import ActionNonAutorisee


def en_erreur_api(erreur):
    """
    Traduit une ErreurMetier d'un service en exception DRF :
    ActionNonAutorisee -> 403 ; erreur rattachée à un champ -> 400 sur ce champ ;
    sinon refus d'état -> 409.
    """
    if isinstance(erreur, ActionNonAutorisee):
        return PermissionDenied(erreur.message)
    if erreur.champ:
        return ValidationError({erreur.champ: [erreur.message]})
    return ConflitMetier(erreur.message)
