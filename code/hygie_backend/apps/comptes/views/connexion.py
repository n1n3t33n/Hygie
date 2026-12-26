from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed, Throttled
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.comptes.services import connexion as service_connexion


class ConnexionView(TokenObtainPairView):
    """
    POST /api/auth/login/ — `identifiant` (téléphone, e-mail ou nom d'utilisateur) et
    `password`. Le blocage après plusieurs échecs (règle C4) est appliqué par
    apps/comptes/backends.py ; la vue le signale seulement par un 429 explicite.
    """

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            if service_connexion.connexion_bloquee(request.data.get('identifiant')):
                raise Throttled(
                    wait=settings.CONNEXION_BLOCAGE_MINUTES * 60,
                    # str() : Throttled concatène le détail, rédigé dans la langue de la requête.
                    detail=str(service_connexion.MESSAGE_TROP_D_ECHECS),
                )
            raise
