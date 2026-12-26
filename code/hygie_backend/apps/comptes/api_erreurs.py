from django.utils.translation import gettext_lazy

from rest_framework import status
from rest_framework.exceptions import APIException


class ConflitMetier(APIException):
    """409 : l'opération est refusée à cause de l'état actuel des données (ex. suppression)."""
    status_code = status.HTTP_409_CONFLICT
    default_detail = gettext_lazy("Opération impossible dans l'état actuel des données.")
    default_code = 'conflit'
