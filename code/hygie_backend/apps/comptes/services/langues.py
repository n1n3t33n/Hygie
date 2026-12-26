"""
Langue des messages (décision du 25/12/2026, Notion Réf. 77) : français par défaut, anglais
sur demande.

  L1 — les réponses de l'API suivent l'en-tête Accept-Language de chaque requête
       (LocaleMiddleware) ; sans en-tête ou pour une langue non proposée, français ;
  L2 — chaque compte garde une langue préférée (Utilisateur.langue), modifiable dans son
       profil : les notifications et les push lui sont rédigées dans cette langue, quelle
       que soit la personne ou la tâche qui les déclenche ;
  L3 — à l'inscription d'un Client, la langue préférée est celle de la requête, sauf choix
       explicite ; un compte créé par un administrateur est en français.
"""
from django.conf import settings
from django.utils import translation

LANGUES_PROPOSEES = tuple(code for code, _ in settings.LANGUAGES)
LANGUE_PAR_DEFAUT = settings.LANGUAGE_CODE


def langue_demandee():
    """L1 / L3 : langue active de la requête si elle est proposée, sinon le français."""
    langue = (translation.get_language() or '').split('-')[0]
    return langue if langue in LANGUES_PROPOSEES else LANGUE_PAR_DEFAUT
