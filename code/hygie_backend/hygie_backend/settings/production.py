"""
Réglages de production — pas encore utilisés (hébergeur non choisi, voir 08 Architecture).
DEBUG reste codé en dur à False ici, volontairement, même si .env venait à contenir DEBUG=True :
en production, on ne veut jamais dépendre d'une variable d'environnement mal configurée.

Toutes les valeurs ajustables se lisent dans l'environnement, avec des défauts prudents
(décision provisoire du 22/12/2026, Réf. 49). Vérification : `manage.py check --deploy`.
"""
from datetime import timedelta

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, REST_FRAMEWORK, SIMPLE_JWT, env

DEBUG = False
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

DATABASES = {
    'default': env.db('DATABASE_URL')
}

# Fichiers statiques collectés au déploiement (collectstatic) ; dossier ignoré par Git.
STATIC_ROOT = BASE_DIR / 'staticfiles'

# --- HTTPS et en-têtes de sécurité ---
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
# Derrière un proxy (hébergeur, répartiteur) qui termine HTTPS : PROXY_HTTPS=True.
if env.bool('PROXY_HTTPS', default=False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
# HSTS : 0 par défaut, car difficile à annuler une fois envoyé aux navigateurs. À monter
# (ex. 31536000) seulement quand HTTPS est stable sur le domaine définitif.
SECURE_HSTS_SECONDS = env.int('HSTS_SECONDES', default=0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = False

# --- Jetons JWT : sessions plus courtes qu'en développement ---
# Un utilisateur actif reste connecté grâce à la rotation des jetons de rafraîchissement ;
# un jeton volé expire vite.
SIMPLE_JWT = {
    **SIMPLE_JWT,
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env.int('JWT_ACCES_MINUTES', default=15)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env.int('JWT_RAFRAICHISSEMENT_JOURS', default=7)),
}

# --- Limitation du nombre de requêtes (essais de mots de passe en masse, abus) ---
# Compteurs gardés dans le cache par défaut (mémoire d'un processus) : suffisant pour un
# seul serveur ; avec plusieurs processus, brancher un cache partagé (Redis).
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_THROTTLE_CLASSES': (
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ),
    'DEFAULT_THROTTLE_RATES': {
        **REST_FRAMEWORK.get('DEFAULT_THROTTLE_RATES', {}),
        'anon': env('LIMITE_ANONYME', default='30/minute'),
        'user': env('LIMITE_UTILISATEUR', default='600/hour'),
    },
}
