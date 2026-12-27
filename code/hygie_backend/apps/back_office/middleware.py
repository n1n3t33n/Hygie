from django.urls import reverse
from django.utils import translation


class BackOfficeEnFrancais:
    """
    B3 (services/acces.py) : les pages du back-office sont servies en français. À placer après
    LocaleMiddleware, qui a choisi la langue de la requête d'après Accept-Language.
    """
    LANGUE = 'fr'

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefixe = None

    def __call__(self, request):
        if self.prefixe is None:
            self.prefixe = reverse('admin:index')
        if request.path.startswith(self.prefixe):
            translation.activate(self.LANGUE)
            request.LANGUAGE_CODE = self.LANGUE
        return self.get_response(request)
