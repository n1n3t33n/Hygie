from django.conf import settings


def badge(request):
    """Pastille d'environnement d'Unfold : rappelle qu'on n'est pas en production."""
    if settings.DEBUG:
        return ['Développement', 'warning']
    return None
