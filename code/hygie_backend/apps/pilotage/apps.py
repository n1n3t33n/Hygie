from django.apps import AppConfig


class PilotageConfig(AppConfig):
    """
    Administration et pilotage (processus P7) : vues de synthèse en lecture seule.
    Aucun modèle propre ; lit les autres apps, dont aucune ne dépend de pilotage.
    """
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.pilotage'
    label = 'pilotage'
